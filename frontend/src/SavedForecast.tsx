import { useEffect, useState } from "react";
import { PlayoffRace } from "./LeagueOverview";
import { api } from "./lib/api";
import type { BackgroundRunRecord, SharedForecast, SnapshotSummary } from "./types/api";

const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
const percentage = new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 1 });
const statusPollMs = 4000;

export function SavedForecast({ snapshot, team, openRun }: {
  snapshot: SnapshotSummary;
  team?: SnapshotSummary["teams"][number];
  openRun: (id: string) => void;
}) {
  const [state, setState] = useState<{ source: SnapshotSummary; value: SharedForecast | null; failed?: boolean }>();
  const [lookup, setLookup] = useState(0);
  const [baseline, setBaseline] = useState<{ snapshotId: string; run: BackgroundRunRecord | null; failed?: boolean }>();
  const snapshotId = snapshot.snapshot_id;
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let completedId: string | null = null;
    const poll = async () => {
      try {
        if (!document.hidden) {
          const run = await api.snapshotBaselineStatus(snapshotId, controller.signal);
          if (controller.signal.aborted) return;
          if (run && (run.snapshot_id !== snapshotId || run.run_type !== "baseline")) {
            throw new Error("Baseline status identity mismatch");
          }
          const nextCompleted = run?.status === "completed" && run.result_available ? run.run_id : null;
          if (nextCompleted && nextCompleted !== completedId) {
            setLookup(current => current + 1);
          }
          completedId = nextCompleted;
          setBaseline({ snapshotId, run });
        }
      } catch {
        if (!controller.signal.aborted) setBaseline({ snapshotId, run: null, failed: true });
      } finally {
        if (!controller.signal.aborted) timer = setTimeout(() => void poll(), statusPollMs);
      }
    };
    void poll();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [snapshotId]);
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    void api.sharedForecast(snapshot, controller.signal).then(value => {
      if (controller.signal.aborted) return;
      if (value && (
        value.snapshot?.league_id !== snapshot.league_id || value.snapshot.season !== snapshot.season ||
        value.run?.snapshot_id !== value.snapshot.snapshot_id ||
        value.result?.provenance?.snapshot_id !== value.snapshot.snapshot_id ||
        value.result.provenance.canonical_sha256 !== value.snapshot.canonical_sha256 ||
        !Array.isArray(value.result.teams)
      )) {
        throw new Error("Saved forecast identity mismatch");
      }
      setState({ source: snapshot, value });
      if (value) {
        const delay = Date.parse(value.run.expires_at_utc) - Date.now();
        if (delay > 0) timer = setTimeout(() => setLookup(current => current + 1), Math.min(delay, 2_147_483_647));
      }
    }).catch(() => {
      if (!controller.signal.aborted) {
        setState(current => ({
          source: snapshot, value: current?.source === snapshot ? current.value : null, failed: true,
        }));
      }
    });
    return () => { controller.abort(); clearTimeout(timer); };
  }, [snapshot, lookup]);
  const active = state?.source === snapshot ? state : undefined;
  const value = active?.value;
  const forecast = value && Date.parse(value.run.expires_at_utc) > Date.now() ? value : null;
  const estimates = forecast?.result.teams.find(item => item.team_id === team?.team_id);
  const currentBaseline = baseline?.snapshotId === snapshotId ? baseline : undefined;
  const status = currentBaseline?.failed ? "Forecast run status unavailable"
    : currentBaseline?.run?.status === "queued" ? "Forecast queued for this snapshot"
    : currentBaseline?.run?.status === "running" ? "Forecast running for this snapshot"
    : currentBaseline?.run?.status === "cancel_requested" ? "Forecast stopping for this snapshot"
    : currentBaseline?.run?.status === "failed" ? "The latest baseline for this snapshot failed"
    : forecast?.snapshot.snapshot_id === snapshotId ? "Saved forecast ready for this snapshot"
    : null;
  return <section className="home-summary" aria-label="Saved forecast">
    <h2>Saved forecast</h2>
    {status && <p role="status">{status}</p>}
    {active?.failed && <p>Saved forecasts could not be checked. <button type="button" className="workspace-action" onClick={() => setLookup(current => current + 1)}>Retry</button></p>}
    {!active ? <p role="status">Checking for a saved forecast…</p>
      : forecast ? <>
        <p>{forecast.snapshot.snapshot_id === snapshot.snapshot_id ? "Active snapshot forecast" : "Earlier snapshot forecast"} · Monte Carlo</p>
        <dl>
          <div><dt>Forecast completed</dt><dd>{dateTime.format(new Date(forecast.run.finished_at_utc!))}</dd></div>
          <div><dt>Forecast snapshot</dt><dd>{dateTime.format(new Date(forecast.snapshot.retrieval_finished_at_utc))}</dd></div>
          <div><dt>Completed paths</dt><dd>{forecast.result.completed_paths.toLocaleString()}</dd></div>
          <div><dt>Run precision target</dt><dd>{forecast.result.league_wide_precision_reached ? "Met" : "Unmet"}</dd></div>
        </dl>
        {estimates && team && <p>{team.display_name} · Playoffs {formatProbability(estimates.playoff_qualification.probability)} · Championship {formatProbability(estimates.championship.probability)}</p>}
        <button id="home-saved-forecast" className="workspace-action" type="button" onClick={() => openRun(forecast.run.run_id)}>View saved forecast in Playoff Race</button>
      </> : !active.failed && <p>No compatible saved forecast is available.</p>}
  </section>;
}

const formatProbability = (value: number | null) => value === null ? "unavailable" : percentage.format(value);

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
