import {useEffect, useRef, useState} from "react";
import {api} from "./lib/api";
import {PlayerIdentity} from "./PlayerIdentity";
import {positionName} from "./SimulationCenter";
import {ProjectedTradeResult} from "./ProjectedTradeResult";
import {replayDraft, type DiscoveryDraft, type DraftTransfer} from "./TradeLab";
import type {ProjectedOpportunityResult, SnapshotSummary} from "./types/api";

type Candidate = ProjectedOpportunityResult["candidates"][number];

function sameTransfers(expected: readonly DraftTransfer[], actual: Candidate["explicit_changes"]) {
  return expected.length === actual.length && expected.every(move => actual.some(row =>
    row.player_id===move.player_id && row.from_team_id===move.from_team_id && row.to_team_id===move.to_team_id));
}

export function discoveryDraft(
  snapshot: SnapshotSummary, candidate: Candidate, team: number, counterparty: number,
): DiscoveryDraft | string {
  if (candidate.limitation || candidate.evaluation_index === null)
    return "This candidate did not complete a projected evaluation.";
  const action = candidate.actions?.[0];
  if (candidate.actions?.length!==1 || !action || action.action_index!==1 ||
      action.action_type!=="trade" || action.conditional || action.team_id!==team ||
      action.counterparty_team_id!==counterparty || action.acquired_player_id!==null ||
      action.dropped_player_id!==null || !action.outgoing_player_ids.length || !action.incoming_player_ids.length)
    return "The ordered intent cannot be reproduced as a supported two-team exchange.";
  const transfers: DraftTransfer[] = [
    ...action.outgoing_player_ids.map(player_id=>({player_id,from_team_id:team,to_team_id:counterparty})),
    ...action.incoming_player_ids.map(player_id=>({player_id,from_team_id:counterparty,to_team_id:team})),
  ];
  if (!sameTransfers(transfers,candidate.explicit_changes)) return "The action and ownership changes disagree.";
  const timed = snapshot.live_scoring;
  const timing = candidate.timeline[0];
  if (timed) {
    const eligibility = new Map(timed.player_earliest_trade_weeks);
    if (candidate.timeline.length!==1 || !timing || !sameTransfers(transfers,timing.transfers) ||
        !timed.supported_trade_weeks?.includes(timing.scoring_week) ||
        transfers.some(move=>!eligibility.has(move.player_id) || eligibility.get(move.player_id)!>timing.scoring_week))
      return "The effective week cannot be verified for this exchange on the active snapshot.";
  } else if (candidate.timeline.length) {
    return "This snapshot cannot reproduce the candidate's effective timeline.";
  }
  const step = {step_id:`discovery-${candidate.candidate_id}`, transfers,
    ...(timing && {timing:"selected" as const, selectedWeek:timing.scoring_week})};
  try {
    replayDraft(snapshot,[step]);
  } catch {
    return "The candidate's player ownership differs from the active roster.";
  }
  return {teamId:team,counterpartyId:counterparty,step};
}

export function ProjectedOpportunities({snapshot, managerTeamId, onHandoff}: {
  snapshot: SnapshotSummary;
  managerTeamId?: number;
  onHandoff?: (draft: DiscoveryDraft, trigger: HTMLButtonElement) => void;
}) {
  const [team, setTeam] = useState(managerTeamId ?? snapshot.teams[0]?.team_id ?? 0);
  const [counterparty, setCounterparty] = useState(snapshot.teams.find(row=>row.team_id!==team)?.team_id ?? 0);
  const [selected,setSelected] = useState<readonly string[]>([]);
  const [result, setResult] = useState<ProjectedOpportunityResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);
  const clear = () => {
    active.current?.abort();
    setResult(null);
    setSelected([]);
    setError(null);
    setBusy(false);
  };
  async function search() {
    clear();
    const request = new AbortController();
    active.current = request;
    setBusy(true);
    try {
      const response = await api.projectedOpportunities(snapshot, team, counterparty, request.signal);
      if (request.signal.aborted) return;
      if (response.snapshot_id !== snapshot.snapshot_id || response.canonical_sha256 !== snapshot.canonical_sha256)
        throw new Error("The projected search belongs to a different snapshot.");
      if ([response.baseline,...response.evaluations].some(output=>output &&
          (output.season.snapshot_id!==snapshot.snapshot_id || output.season.canonical_sha256!==snapshot.canonical_sha256)))
        throw new Error("A projected comparison belongs to a different snapshot.");
      setResult(response);
    } catch (reason) {
      if (!request.signal.aborted) setError(reason instanceof Error ? reason.message : "Projected search unavailable.");
    } finally {
      if (!request.signal.aborted) setBusy(false);
    }
  }
  const player = (id: number) => snapshot.players.find(row => row.player_id === id)?.display_name ?? String(id);
  const rank = (season: NonNullable<ProjectedOpportunityResult["baseline"]>, id: number) =>
    season.season.teams.find(row=>row.team_id===id)?.final_regular_rank ?? "Unavailable";
  const compared = result?.candidates.filter(row=>selected.includes(row.candidate_id)) ?? [];
  const points = (season: NonNullable<ProjectedOpportunityResult["baseline"]>, id:number) =>
    season.season.teams.find(row=>row.team_id===id)?.final_regular_standing.points_for.toFixed(1) ?? "Unavailable";
  const teams = new Map(snapshot.teams.map(row=>[row.team_id,row]));
  const players = new Map(snapshot.players.map(row=>[row.player_id,row]));
  const rosterSummary=(id:number)=>{
    const counts=new Map<number,number>();
    for(const row of snapshot.roster_assignments){
      if(row.team_id!==id)continue;
      const position=players.get(row.player_id)?.default_position_id;
      if(position!==undefined)counts.set(position,(counts.get(position)??0)+1);
    }
    return <article className="trade-finder-roster"><h3>{teams.get(id)?.display_name ?? "Team unavailable"}</h3>
      {counts.size ? <ul className="team-position-summary" aria-label="Saved roster composition">
        {[...counts].sort(([a],[b])=>a-b).map(([position,count])=><li key={position}>{positionName(position)} <b>{count}</b></li>)}
      </ul> : <p>Saved roster composition unavailable.</p>}</article>;
  };
  return <section className="card trade-finder" aria-labelledby="projected-opportunities-title">
    <h2 id="projected-opportunities-title">Projected trade opportunities</h2>
    <p>Compare up to six one-for-one exchanges against the unchanged season.</p>
    <div className="transaction-search"><label>Requesting team <select value={team} onChange={event => {clear(); setTeam(Number(event.target.value));}}>
      {snapshot.teams.map(row => <option key={row.team_id} value={row.team_id}>{row.display_name}</option>)}
    </select></label>
    <label>Counterparty <select value={counterparty} onChange={event => {clear(); setCounterparty(Number(event.target.value));}}>
      {snapshot.teams.map(row => <option key={row.team_id} value={row.team_id}>{row.display_name}</option>)}
    </select></label>
    <button className="primary-button" onClick={() => void search()} disabled={busy || !team || !counterparty || team === counterparty}>
      {busy ? "Evaluating exchanges..." : "Find projected trades"}
    </button></div>
    <div className="participant-comparisons">{rosterSummary(team)}{rosterSummary(counterparty)}</div>
    {error && <p role="alert">{error}</p>}
    {result && <>
      <p role="status">{result.candidates.length} retained candidates from {result.generated_candidates} generated.
        {" "}{result.evaluations.length} distinct season evaluations.
        {!result.candidate_coverage_complete && ` Candidate coverage incomplete. ${result.truncation_reason ?? ""}`}
        {!result.evaluation_coverage_complete && " Evaluation coverage incomplete."}
      </p>
      <p>Each comparison shows one projected outcome. No probability ranking is calculated.</p>
      {compared.length===2 && result.baseline && <section aria-label="Projected trade comparison">
        <h3>Compare two projected exchanges</h3>
        <p>Both options use this search?s unchanged season. This deterministic projection has no probability intervals.</p>
        {compared[0].evaluation_index===compared[1].evaluation_index &&
          <p>Both paths share the same evaluated outcome.</p>}
        <div className="table-wrap"><table>
          <caption>Regular-season results for the requesting team</caption>
          <thead><tr><th scope="col">Option</th><th scope="col">Projected rank</th><th scope="col">Projected points</th></tr></thead>
          <tbody><tr><th scope="row">Unchanged roster</th><td>{rank(result.baseline,team)}</td><td>{points(result.baseline,team)}</td></tr>
            {compared.map(option=>{
              const season = result.evaluations[option.evaluation_index!];
              return <tr key={option.candidate_id}><th scope="row">
                {option.explicit_changes.map(move=>player(move.player_id)).join(" / ")}
                {option.timeline.map(trade=>` / Week ${trade.scoring_week}`)}
              </th><td>{rank(season,team)}</td><td>{points(season,team)}</td></tr>;
            })}
          </tbody>
        </table></div>
      </section>}
      {result.candidates.map(candidate => {
        const season = candidate.evaluation_index === null ? null : result.evaluations[candidate.evaluation_index];
        const draft = result.baseline && season ? discoveryDraft(snapshot,candidate,team,counterparty) :
          "A completed comparison is needed to verify the discovery candidate.";
        return <details className="transaction-candidate" key={candidate.candidate_id}>
          <summary>{candidate.explicit_changes.map(move => player(move.player_id)).join(" / ")}
            {candidate.timeline.map(trade => ` / Week ${trade.scoring_week}`)}
            {result.baseline && season && <small>Requester rank {rank(result.baseline,team)} to {rank(season,team)} / Counterparty rank {rank(result.baseline,counterparty)} to {rank(season,counterparty)}</small>}
            {!season && <small>Unevaluated</small>}
          </summary>
          <div className="participant-comparisons trade-candidate-sides">
            {[team,counterparty].map(id=><section key={id}><h4>{teams.get(id)?.display_name ?? "Team unavailable"} sends</h4>
              {candidate.explicit_changes.filter(move=>move.from_team_id===id).map(move=>{
                const row=players.get(move.player_id);
                return <div key={move.player_id}><PlayerIdentity name={player(move.player_id)}
                  position={row && positionName(row.default_position_id)} nflTeam={row?.nfl_team_abbreviation} injuryStatus={row?.injury_status??null}/></div>;
              })}
            </section>)}
          </div>
          {typeof draft!=="string" && <label><input type="checkbox"
            checked={selected.includes(candidate.candidate_id)}
            disabled={selected.length===2 && !selected.includes(candidate.candidate_id)}
            onChange={event=>setSelected(ids=>event.target.checked
              ? [...ids,candidate.candidate_id] : ids.filter(id=>id!==candidate.candidate_id))}/>
            Compare this projected exchange
          </label>}
          {candidate.limitation && <p>{candidate.limitation}</p>}
          {candidate.caveats.length > 0 && <ul>{candidate.caveats.map(text =>
            <li key={text}>{text.replaceAll("_", " ")}</li>)}</ul>}
          {onHandoff && (typeof draft==="string" ? <p>Editable evaluation unavailable. {draft}</p> :
            <button type="button" className="primary-button" onClick={event=>onHandoff(draft,event.currentTarget)}>Open in Trade Analyzer</button>)}
          {result.baseline && season && <ProjectedTradeResult snapshot={snapshot} result={{
            ...candidate, scenario_id: candidate.candidate_id,
            baseline: result.baseline.season, hypothetical: season.season,
            baseline_final_roster: result.baseline.final_roster, hypothetical_final_roster: season.final_roster,
          }} decisionFirst/>}
        </details>;
      })}
    </>}
  </section>;
}
