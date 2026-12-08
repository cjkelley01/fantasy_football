import { useEffect, useState } from "react";
import { api } from "./lib/api";
import type { CglHistory } from "./types/api";

export function useCglHistory() {
  const [history, setHistory] = useState<CglHistory | null>();
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    void api.cglHistory(controller.signal).then(
      value => { if (!controller.signal.aborted) setHistory(value); },
      () => { if (!controller.signal.aborted) setError(true); },
    );
    return () => controller.abort();
  }, []);
  return { history, error };
}
