use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use std::cmp::Ordering;

type Record = (u32, u32, u32, f64, f64);
type Match = (usize, usize);
type Source = (u8, usize); // seed, winner, loser
type Node = (Vec<usize>, Vec<Source>, Option<usize>); // weeks, sources, first place
type Path = (u64, Vec<f64>);
type RosterCell = (i64, i64, Option<i64>, String, Option<i64>, Option<i64>, Option<String>, Option<String>);
type StateUpdate = (usize, usize, i64, Vec<(usize, RosterCell)>, Vec<usize>, Vec<Option<u32>>, Vec<Option<u32>>, Vec<Vec<usize>>);
type StateMirror = (Vec<RosterCell>, Vec<usize>, Vec<Option<u32>>, Vec<Option<u32>>, usize, usize, i64);
type Outcome = (u64, Vec<Record>, Vec<Vec<f64>>, Vec<usize>, Vec<usize>);

fn err(message: &str) -> PyErr {
    PyValueError::new_err(message.to_owned())
}

// Error-free expansion plus the final half-even correction used by math.fsum.
// Preserve iteration order and reject intermediate overflow, even if later
// terms would cancel it. All inputs to this boundary are finite binary64.
fn fsum(values: impl IntoIterator<Item = f64>) -> PyResult<f64> {
    let mut partials: Vec<f64> = Vec::new();
    for mut x in values {
        let mut kept = 0;
        for index in 0..partials.len() {
            let mut y = partials[index];
            if x.abs() < y.abs() {
                std::mem::swap(&mut x, &mut y);
            }
            let hi = x + y;
            if !hi.is_finite() {
                return Err(err("intermediate overflow in fsum"));
            }
            let lo = y - (hi - x);
            if lo != 0.0 {
                partials[kept] = lo;
                kept += 1;
            }
            x = hi;
        }
        partials.truncate(kept);
        if x != 0.0 {
            partials.push(x);
        }
    }
    let mut hi = partials.pop().unwrap_or(0.0);
    while let Some(y) = partials.pop() {
        let x = hi;
        hi = x + y;
        let lo = y - (hi - x);
        if lo != 0.0 {
            if partials.last().is_some_and(|next| (*next < 0.0 && lo < 0.0) || (*next > 0.0 && lo > 0.0)) {
                let twice = lo * 2.0;
                let corrected = hi + twice;
                if corrected - hi == twice {
                    hi = corrected;
                }
            }
            break;
        }
    }
    Ok(hi)
}

fn percentage(row: &Record) -> (u64, u64) {
    let (w, l, t) = (u64::from(row.0), u64::from(row.1), u64::from(row.2));
    (2 * w + t, (2 * (w + l + t)).max(1))
}

fn compare_percentage(left: &Record, right: &Record) -> Ordering {
    let (a, b) = percentage(left);
    let (c, d) = percentage(right);
    (u128::from(a) * u128::from(d)).cmp(&(u128::from(c) * u128::from(b)))
}

fn seed_order(records: &[Record]) -> Vec<usize> {
    let mut seeds: Vec<usize> = (0..records.len()).collect();
    seeds.sort_by(|&a, &b| compare_percentage(&records[b], &records[a])
        .then_with(|| records[b].3.partial_cmp(&records[a].3).unwrap())
        .then_with(|| a.cmp(&b)));
    if seeds.windows(2).any(|p| {
        let (a, b) = (records[p[0]], records[p[1]]);
        compare_percentage(&a, &b) == Ordering::Equal
            && ((a.0, a.1, a.2) != (b.0, b.1, b.2) || a.3 == b.3)
    }) {
        return Vec::new();
    }
    seeds
}

fn update_records(records: &mut [Record], scores: &[f64], matches: &[Match]) -> PyResult<()> {
    for &(home, away) in matches {
        let (h, a) = (scores[home], scores[away]);
        for (team, pf, pa) in [(home, h, a), (away, a, h)] {
            let row = &mut records[team];
            if pf > pa { row.0 += 1; }
            else if pf < pa { row.1 += 1; }
            else { row.2 += 1; }
            row.3 += pf;
            row.4 += pa;
            if !row.3.is_finite() || !row.4.is_finite() {
                return Err(err("non-finite cumulative standing"));
            }
        }
    }
    Ok(())
}

#[pyclass(frozen)]
struct PreparedSeason {
    initial: Vec<Record>,
    starters: Vec<Vec<Vec<usize>>>,
    regular: Vec<Vec<Match>>,
    postseason: Vec<Node>,
    score_count: usize,
}

#[pymethods]
impl PreparedSeason {
    #[new]
    fn new(version: u32, initial: Vec<Record>, starters: Vec<Vec<Vec<usize>>>,
           regular: Vec<Vec<Match>>, postseason: Vec<Node>, score_count: usize) -> PyResult<Self> {
        let teams = initial.len();
        if version != 1 || teams == 0 || teams > 32 || starters.is_empty()
            || starters.len() > 32 || regular.len() != starters.len()
            || score_count > 100_000 || postseason.len() > 128
            || initial.iter().any(|r| r.0 > 10000 || r.1 > 10000 || r.2 > 10000
                || !r.3.is_finite() || !r.4.is_finite())
            || starters.iter().any(|week| week.len() != teams ||
                week.iter().flatten().any(|&i| i >= score_count))
            || regular.iter().flatten().any(|&(a, b)| a >= teams || b >= teams || a == b)
        {
            return Err(err("invalid prepared season v1"));
        }
        let mut places = vec![false; teams];
        for (index, (weeks, sources, place)) in postseason.iter().enumerate() {
            if weeks.is_empty() || weeks.iter().any(|&w| w >= starters.len())
                || !(1..=2).contains(&sources.len())
                || sources.iter().any(|&(kind, i)| match kind {
                    0 => i >= teams,
                    1 | 2 => i >= index || (kind == 2 && postseason[i].1.len() != 2),
                    _ => true,
                })
            {
                return Err(err("invalid prepared bracket v1"));
            }
            if let Some(place) = *place {
                if place.checked_add(1).is_none_or(|next| next >= teams)
                    || sources.len() != 2 || places[place] || places[place + 1]
                {
                    return Err(err("invalid placement pair"));
                }
                places[place] = true;
                places[place + 1] = true;
            }
        }
        if places.contains(&false) {
            return Err(err("incomplete placement coverage"));
        }
        Ok(Self { initial, starters, regular, postseason, score_count })
    }

    fn run(&self, py: Python<'_>, version: u32, paths: Vec<Path>) -> PyResult<Vec<Outcome>> {
        if version != 1 || paths.len() > 32 || paths.windows(2).any(|p| p[0].0 >= p[1].0)
            || paths.iter().any(|(_, scores)| scores.len() != self.score_count
                || scores.iter().any(|s| !s.is_finite()))
        {
            return Err(err("invalid ordered path batch v1"));
        }
        py.allow_threads(|| paths.into_iter().map(|(i, scores)| self.execute(i, &scores)).collect())
    }

    // A single interpreter entry per ordered batch. Python owns the existing
    // transaction cache and returns sparse effects plus frozen score columns.
    fn run_weekly(
        &self, version: u32, paths: Vec<Path>, initial_roster: Vec<RosterCell>,
        boundary: &Bound<'_, PyAny>,
    ) -> PyResult<Vec<(Option<Outcome>, Vec<Vec<f64>>, Option<StateMirror>)>> {
        if version != 1 || paths.len() > 32 || paths.windows(2).any(|p| p[0].0 >= p[1].0)
            || paths.iter().any(|(_, scores)| scores.len() != self.score_count
                || scores.iter().any(|s| !s.is_finite()))
        {
            return Err(err("invalid persistent path batch v1"));
        }
        let mut results = Vec::with_capacity(paths.len());
        for (index, scores) in paths {
            let mut roster = initial_roster.clone();
            let mut cycle = 0;
            let mut ledger_length = 0;
            let mut final_window = (Vec::new(), Vec::new(), Vec::new(), 0);
            let mut weeks = Vec::with_capacity(self.starters.len());
            let mut records = self.initial.clone();
            for offset in 0..self.starters.len() {
                let update: Option<StateUpdate> = boundary.call1((index, offset, ledger_length, seed_order(&records)))?.extract()?;
                let Some((next_cycle, next_length, period, changes, priority, season_counts,
                          matchup_counts, starters)) = update else { break };
                let teams = self.initial.len();
                let mut sorted_priority = priority.clone();
                sorted_priority.sort_unstable();
                if (offset > 0 && next_cycle != cycle + 1)
                    || next_length < ledger_length
                    || sorted_priority != (0..teams).collect::<Vec<_>>()
                    || season_counts.len() != teams || matchup_counts.len() != teams
                    || starters.len() != teams || starters.iter().flatten().any(|&i| i >= scores.len())
                    || changes.iter().any(|(i, _)| *i >= roster.len())
                    || changes.windows(2).any(|p| p[0].0 >= p[1].0)
                {
                    return Err(err("invalid atomic weekly update"));
                }
                // Apply the fully validated delta to the private path. A
                // subsequent error drops the whole batch before publication.
                for (slot, cell) in changes { roster[slot] = cell; }
                let players = roster.len();
                if players == 0 || starters.iter().enumerate().any(|(team, columns)| {
                    columns.iter().any(|&column| column / players != offset
                        || roster[column % players].0 != team as i64)
                }) {
                    return Err(err("frozen lineup conflicts with indexed ownership"));
                }
                let totals = starters.iter().map(|slots| fsum(slots.iter().map(|&i| scores[i])))
                    .collect::<PyResult<Vec<_>>>()?;
                update_records(&mut records, &totals, &self.regular[offset])?;
                cycle = next_cycle;
                ledger_length = next_length;
                final_window = (priority, season_counts, matchup_counts, period);
                weeks.push(totals);
            }
            if weeks.len() == self.starters.len() {
                let (priority, season_counts, matchup_counts, period) = final_window;
                let mirror = (roster, priority, season_counts, matchup_counts, cycle, ledger_length, period);
                results.push((Some(self.place(index, records, weeks)?), Vec::new(), Some(mirror)));
            } else {
                results.push((None, weeks, None));
            }
        }
        Ok(results)
    }
}

impl PreparedSeason {
    fn execute(&self, index: u64, scores: &[f64]) -> PyResult<Outcome> {
        let weeks: Vec<Vec<f64>> = self.starters.iter().map(|week| {
            week.iter().map(|slots| fsum(slots.iter().map(|&i| scores[i]))).collect()
        }).collect::<PyResult<_>>()?;
        self.finish(index, weeks)
    }

    fn finish(&self, index: u64, weeks: Vec<Vec<f64>>) -> PyResult<Outcome> {
        let mut records = self.initial.clone();
        for (scores, matches) in weeks.iter().zip(&self.regular) {
            update_records(&mut records, scores, matches)?;
        }
        self.place(index, records, weeks)
    }

    fn place(&self, index: u64, records: Vec<Record>, weeks: Vec<Vec<f64>>) -> PyResult<Outcome> {
        let seeds = seed_order(&records);
        if seeds.is_empty() {
            return Ok((index, records, weeks, Vec::new(), Vec::new()));
        }
        let mut seed_for_team = vec![0; seeds.len()];
        for (seed, &team) in seeds.iter().enumerate() { seed_for_team[team] = seed; }
        let mut resolved: Vec<(usize, usize)> = Vec::with_capacity(self.postseason.len());
        let mut placements = vec![0; seeds.len()];
        for (period, sources, place) in &self.postseason {
            let team = |(kind, i): Source| match kind {
                0 => seeds[i],
                1 => resolved[i].0,
                _ => resolved[i].1,
            };
            let home = team(sources[0]);
            let Some(&other) = sources.get(1) else {
                resolved.push((home, home));
                continue;
            };
            let away = team(other);
            if home == away { return Err(err("bracket sources resolved to the same team")); }
            let h = fsum(period.iter().map(|&w| weeks[w][home]))?;
            let a = fsum(period.iter().map(|&w| weeks[w][away]))?;
            let (winner, loser) = if h > a || (h == a && seed_for_team[home] < seed_for_team[away]) {
                (home, away)
            } else { (away, home) };
            resolved.push((winner, loser));
            if let Some(place) = *place {
                placements[place] = winner;
                placements[place + 1] = loser;
            }
        }
        let mut seen = vec![false; seeds.len()];
        for &team in &placements {
            if seen[team] { return Err(err("duplicate final team placement")); }
            seen[team] = true;
        }
        Ok((index, records, weeks, seeds, placements))
    }
}

#[pymodule]
fn _fantasyos_native_season(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_class::<PreparedSeason>()?;
    Ok(())
}
