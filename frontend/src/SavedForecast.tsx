import { useEffect, useState } from "react";
import { useSharedForecast } from "./useSharedForecast";
import { PlayoffRace } from "./LeagueOverview";
import { api } from "./lib/api";
import type { BackgroundRunRecord, SnapshotSummary } from "./types/api";

const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
const percentage = new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 1 });

export function SavedForecast({ snapshot, team, openRun }: {
  snapshot: SnapshotSummary;
  team?: SnapshotSummary["teams"][number];
  openRun: (id: string) => void;
}) {
  const lookup = useSharedForecast(snapshot);
  return <SavedForecastSummary snapshot={snapshot} team={team} openRun={openRun} lookup={lookup}/>;
}

export function SavedForecastSummary({snapshot,team,openRun,lookup,heading="Saved forecast",compact=false}:{
  snapshot:SnapshotSummary;
  team?:SnapshotSummary["teams"][number];
  openRun:(id:string)=>void;
  lookup:ReturnType<typeof useSharedForecast>;
  heading?:string;
  compact?:boolean;
}) {
  const {forecast,status,loading,failed,retry}=lookup;
  const estimates = forecast?.result.teams.find(item => item.team_id === team?.team_id);
  const preliminary = forecast && (!forecast.result.league_wide_precision_reached ||
    (estimates && (!estimates.playoff_qualification.precision_reached || !estimates.championship.precision_reached)));
  return <section className="home-summary" aria-label="Saved forecast">
    <h2>{heading}</h2>
    {status && (!compact || status!=="Saved forecast ready for this snapshot") && <p role="status">{status}</p>}
    {failed && <p>Saved forecasts could not be checked. <button type="button" className="workspace-action" onClick={retry}>Retry</button></p>}
    {loading ? <p role="status">Checking for a saved forecast…</p>
      : forecast ? <>
        <p>{forecast.snapshot.snapshot_id === snapshot.snapshot_id ? "Active snapshot forecast" : "Earlier snapshot forecast"} · Monte Carlo</p>
        {compact && <p>Outcome model: {forecast.result.provenance.model_id}. Predictive calibration is unverified.</p>}
        {preliminary && <p className="forecast-qualification"><strong>Preliminary forecast.</strong> One or more precision targets remain unmet.</p>}
        {compact && estimates && <div className="home-probabilities">
          <ForecastMetric label="Championship" probability={estimates.championship.probability}/>
          <ForecastMetric label="Playoff qualification" probability={estimates.playoff_qualification.probability}/>
        </div>}
        {compact ? <details><summary>Forecast evidence</summary><p>{forecast.snapshot.snapshot_id===snapshot.snapshot_id?"Active snapshot forecast":"Earlier snapshot forecast"} / Monte Carlo</p><RunFacts forecast={forecast}/></details> :
          <RunFacts forecast={forecast}/>}
        {!compact && estimates && team && <p>{team.display_name} / Playoffs {formatProbability(estimates.playoff_qualification.probability)} / Championship {formatProbability(estimates.championship.probability)}</p>}
        <button id="home-saved-forecast" className="workspace-action" type="button" onClick={() => openRun(forecast.run.run_id)}>View saved forecast in Playoff Race</button>
      </> : !failed && <p>No compatible saved forecast is available.</p>}
  </section>;
}

function ForecastMetric({label,probability}:{label:string;probability:number|null}) {
  return <div className="home-probability">
    <div><span>{label}</span><strong>{formatProbability(probability)}</strong></div>
    {probability!==null && <meter min={0} max={1} value={probability} aria-label={label}/>}
  </div>;
}

function RunFacts({forecast}:{forecast:NonNullable<ReturnType<typeof useSharedForecast>["forecast"]>}) {
  return <dl>
    <div><dt>Forecast completed</dt><dd>{dateTime.format(new Date(forecast.run.finished_at_utc!))}</dd></div>
    <div><dt>Forecast snapshot</dt><dd>{dateTime.format(new Date(forecast.snapshot.retrieval_finished_at_utc))}</dd></div>
    <div><dt>Outcome model</dt><dd>{forecast.result.provenance.model_id}</dd></div>
    <div><dt>Completed paths</dt><dd>{forecast.result.completed_paths.toLocaleString()}</dd></div>
    <div><dt>Run precision target</dt><dd>{forecast.result.league_wide_precision_reached ? "Met" : "Unmet"}</dd></div>
  </dl>;
}

export const formatProbability = (value: number | null) => value === null ? "unavailable" : percentage.format(value);

export function SavedForecastEvidence({ runId }: { runId: string }) {
  const [evidence, setEvidence] = useState<{ run: BackgroundRunRecord; snapshot: SnapshotSummary } | null>();
  useEffect(() => {
    const controller = new AbortController();
    const load = async () => {
      const run = await api.run(runId, controller.signal);
      if (run.run_id !== runId || run.run_type !== "baseline" || run.status !== "completed" || !run.result_available) {
        throw new Error("Run is unavailable");
      }
      const snapshot = await api.snapshot(run.snapshot_id, controller.signal);
      if (snapshot.snapshot_id !== run.snapshot_id) throw new Error("Snapshot identity mismatch");
      if (!controller.signal.aborted) setEvidence({ run, snapshot });
    };
    void load().catch(() => {
      if (!controller.signal.aborted) setEvidence(null);
    });
    return () => controller.abort();
  }, [runId]);
  if (!evidence) return <section className="surface workspace-page">
    <h1>Retained forecast evidence</h1>
    <p role="status">{evidence === null ? "This saved forecast or its source snapshot is unavailable." : "Loading the saved forecast…"}</p>
  </section>;
  return <PlayoffRace contextual snapshot={evidence.snapshot} runs={[evidence.run]} preferredRunId={runId}/>;
}
