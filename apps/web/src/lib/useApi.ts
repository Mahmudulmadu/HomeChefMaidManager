"use client";

import { useCallback, useEffect, useState } from "react";
import { DATA_CHANGED_EVENT, errorText } from "./api";

interface State<T> {
  fetcher: (() => Promise<T>) | null;
  tick: number;
  data: T | undefined;
  error: string | null;
}

/**
 * Loads data with a stable fetcher (a module function or a useCallback).
 * When the fetcher changes (for example a new month), old data is hidden.
 */
export function useApi<T>(fetcher: () => Promise<T>) {
  const [tick, setTick] = useState(0);
  const [state, setState] = useState<State<T>>({ fetcher: null, tick: -1, data: undefined, error: null });

  useEffect(() => {
    let active = true;
    fetcher().then(
      (data) => {
        if (active) setState({ fetcher, tick, data, error: null });
      },
      (err: unknown) => {
        if (active)
          setState((s) => ({ fetcher, tick, data: s.fetcher === fetcher ? s.data : undefined, error: errorText(err) }));
      },
    );
    return () => {
      active = false;
    };
  }, [fetcher, tick]);

  const reload = useCallback(() => setTick((n) => n + 1), []);
  const setData = useCallback((update: T | ((prev: T | undefined) => T | undefined)) => {
    setState((s) => ({
      ...s,
      data: typeof update === "function" ? (update as (prev: T | undefined) => T | undefined)(s.data) : update,
    }));
  }, []);

  const sameFetcher = state.fetcher === fetcher;
  return {
    data: sameFetcher ? state.data : undefined,
    error: sameFetcher ? state.error : null,
    loading: !sameFetcher || state.tick !== tick,
    reload,
    setData,
  };
}

/** Reload a card when another card changes shared data (see notifyDataChanged). */
export function useReloadOnDataChange(reload: () => void) {
  useEffect(() => {
    window.addEventListener(DATA_CHANGED_EVENT, reload);
    return () => window.removeEventListener(DATA_CHANGED_EVENT, reload);
  }, [reload]);
}
