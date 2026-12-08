import { useState } from "react";
import type { CglHistory } from "./types/api";
import { useCglHistory } from "./useCglHistory";

const number = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
type Season = CglHistory["seasons"][number];
type Metric = "wins" | "points_for";

export function RecordsLeaderboards({ openSeason }: { openSeason: (year: number) => void }) {
  const { history, error } = useCglHistory();
  const [year, setYear] = useState("");
  const seasons = history?.seasons.filter(season => year === "" || season.season === Number(year));
  return <div className="surface workspace-page">
    <section className="hero workspace-page-heading">
      <div><h1>Records &amp; Leaderboards</h1><p>Regular-season team records from completed CGL seasons</p></div>
      {!!history?.seasons.length && <label className="snapshot-control">
        <span>Season</span>
        <select value={year} onChange={event => setYear(event.target.value)}>
          <option value="">All completed seasons</option>
          {[...history.seasons].reverse().map(season => <option key={season.season}>{season.season}</option>)}
        </select>
      </label>}
    </section>
    {error ? <p role="alert">CGL history could not be loaded from the local service.</p>
      : history === undefined ? <p role="status">Loading season history…</p>
      : !history ? <p>CGL history is not configured.</p>
      : !seasons?.length ? <p>The configured archive contains no completed seasons.</p>
      : <>
        <Leaderboard title="Most regular-season wins" metric="wins" seasons={seasons} openSeason={openSeason}/>
        <Leaderboard title="Most regular-season points" metric="points_for" seasons={seasons} openSeason={openSeason}/>
        <p>Source · CGL Record Book revision <code>{history.source.revision.slice(0,12)}</code> · Seasons {seasons.map(season => season.season).join(", ")}</p>
      </>}
  </div>;
}

function Leaderboard({ title, metric, seasons, openSeason }: {
  title: string; metric: Metric; seasons: Season[]; openSeason: (year: number) => void;
}) {
  const entries = seasons.flatMap(season => season.teams.map(team => ({
    year: season.season, team, value: team.regular_season[metric],
  }))).sort((a, b) => b.value - a.value || b.year - a.year || a.team.team_id - b.team.team_id);
  let rank = 0;
  const rows = entries.map((entry, index) => {
    if (index === 0 || entry.value !== entries[index-1].value) rank = index + 1;
    return {...entry, rank};
  }).filter(entry => entry.rank <= 5);
  return <section className="card">
    <div className="card-head"><h2>{title}</h2><span>Top five ranks, including ties</span></div>
    <div className="table-wrap workspace-table" role="region" aria-label={title} tabIndex={0}>
      <table aria-label={title}>
        <thead><tr><th scope="col">Rank</th><th scope="col">Team</th><th scope="col">Season</th><th scope="col">{metric === "wins" ? "Wins" : "Points for"}</th></tr></thead>
        <tbody>{rows.map(({year, team, value, rank: place}) => <tr key={`${year}:${team.team_id}`}>
          <td>{place}</td><th scope="row">{team.team_name}</th>
          <td><button type="button" className="workspace-action" onClick={() => openSeason(year)} aria-label={`View ${year} standings for ${team.team_name}`}>{year}</button></td>
          <td>{number.format(value)}</td>
        </tr>)}</tbody>
      </table>
    </div>
  </section>;
}
