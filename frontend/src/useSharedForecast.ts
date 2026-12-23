import {useEffect,useState} from "react";
import {api} from "./lib/api";
import type {BackgroundRunRecord,SharedForecast,SnapshotSummary} from "./types/api";

const statusPollMs = 4000;

export function useSharedForecast(snapshot?:SnapshotSummary) {
  const [state, setState] = useState<{ source: SnapshotSummary; value: SharedForecast | null; failed?: boolean; incompatible?: boolean }>();
  const [lookup, setLookup] = useState(0);
  const [baseline, setBaseline] = useState<{ snapshotId: string; run: BackgroundRunRecord | null; failed?: boolean }>();
  const snapshotId = snapshot?.snapshot_id;
  useEffect(() => {
    if(!snapshotId)return;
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
    if(!snapshot || !snapshotId)return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    void api.sharedForecast(snapshot, controller.signal).then(value => {
      if (controller.signal.aborted) return;
      if (value && (
        value.snapshot?.league_id !== snapshot.league_id || value.snapshot.season !== snapshot.season ||
        value.run?.snapshot_id !== value.snapshot.snapshot_id ||
        value.run.run_type !== "baseline" || value.run.status !== "completed" || !value.run.result_available ||
        (value.snapshot.snapshot_id === snapshotId && value.snapshot.canonical_sha256 !== snapshot.canonical_sha256) ||
        value.result?.provenance?.snapshot_id !== value.snapshot.snapshot_id ||
        value.result.provenance.canonical_sha256 !== value.snapshot.canonical_sha256 ||
        !Array.isArray(value.result.teams)
      )) {
        setState({ source: snapshot, value: null, failed: true, incompatible: true });
        return;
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
  const currentBaseline = baseline?.snapshotId === snapshotId ? baseline : undefined;
  const status = currentBaseline?.failed ? "Forecast run status unavailable"
    : currentBaseline?.run?.status === "queued" ? "Forecast queued for this snapshot"
    : currentBaseline?.run?.status === "running" ? "Forecast running for this snapshot"
    : currentBaseline?.run?.status === "cancel_requested" ? "Forecast stopping for this snapshot"
    : currentBaseline?.run?.status === "failed" ? "The latest baseline for this snapshot failed"
    : currentBaseline?.run?.status === "cancelled" ? "The latest baseline for this snapshot was cancelled"
    : currentBaseline?.run?.status === "interrupted" ? "The latest baseline for this snapshot was interrupted"
    : value && !forecast ? "The saved forecast expired"
    : forecast?.snapshot.snapshot_id === snapshotId ? "Saved forecast ready for this snapshot"
    : null;
  return {forecast, status, loading:!active, failed:active?.failed, incompatible:active?.incompatible, retry:()=>setLookup(current=>current+1)};
}
