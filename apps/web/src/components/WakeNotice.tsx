"use client";

import { CloudOff, Loader2 } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import * as api from "@/lib/api";
import { t } from "@/lib/strings";
import { Button } from "./ui";

/** A warm server answers well within this; only a sleeping one is slower. */
const SHOW_AFTER_MS = 1500;
/** The server scales to zero after about 5 quiet minutes: check again after 4. */
const RECHECK_AFTER_MS = 4 * 60 * 1000;
const GIVE_UP_MS = 120_000;

/**
 * The demo's server scales to zero when nobody uses it (to keep its cost near zero), and the first request after
 * a pause waits while it starts. The pages load at once from static hosting; this notice explains the wait so a
 * visitor does not think the site is broken. Data requests simply wait meanwhile (no timeout).
 */
export function WakeNotice() {
  const [state, setState] = useState<"idle" | "waking" | "failed">("idle");
  const [seconds, setSeconds] = useState(0);
  const running = useRef(false);

  const check = useCallback(async () => {
    if (running.current) return;
    running.current = true;
    const started = Date.now();
    const show = window.setTimeout(() => setState("waking"), SHOW_AFTER_MS);
    const tick = window.setInterval(() => setSeconds(Math.round((Date.now() - started) / 1000)), 1000);
    try {
      while (Date.now() - started < GIVE_UP_MS) {
        try {
          await api.getHealth();
          setState("idle");
          return;
        } catch {
          // Not up yet (or a brief gateway error while it starts): try again.
          await new Promise((resolve) => window.setTimeout(resolve, 3000));
        }
      }
      setState("failed");
    } finally {
      window.clearTimeout(show);
      window.clearInterval(tick);
      setSeconds(0);
      running.current = false;
    }
  }, []);

  useEffect(() => {
    void check();
    // After a long quiet spell the next click or key press may wake the server: explain that wait too.
    const maybeAsleep = () => {
      if (Date.now() - api.lastResponseTime() > RECHECK_AFTER_MS) void check();
    };
    const onVisible = () => {
      if (document.visibilityState === "visible") maybeAsleep();
    };
    document.addEventListener("visibilitychange", onVisible);
    window.addEventListener("pointerdown", maybeAsleep);
    window.addEventListener("keydown", maybeAsleep);
    return () => {
      document.removeEventListener("visibilitychange", onVisible);
      window.removeEventListener("pointerdown", maybeAsleep);
      window.removeEventListener("keydown", maybeAsleep);
    };
  }, [check]);

  if (state === "idle") return null;
  const waking = state === "waking";
  return (
    <div className="pointer-events-none fixed inset-x-0 top-0 z-50 flex justify-center px-3 pt-3">
      <div
        role="status"
        aria-live="polite"
        className="pointer-events-auto flex w-full max-w-md items-start gap-3 rounded-2xl border border-brand-200 bg-white p-4 shadow-lg"
      >
        {waking ? (
          <Loader2 className="mt-0.5 h-5 w-5 shrink-0 animate-spin text-brand-700" aria-hidden />
        ) : (
          <CloudOff className="mt-0.5 h-5 w-5 shrink-0 text-red-700" aria-hidden />
        )}
        <div className="text-sm">
          <p className="font-semibold text-stone-900">{waking ? t.wake.title : t.wake.failedTitle}</p>
          <p className="mt-1 text-stone-600">{waking ? t.wake.body : t.wake.failedBody}</p>
          {waking && seconds > 0 ? <p className="mt-1 text-xs text-stone-500">{t.wake.elapsed(seconds)}</p> : null}
          {waking ? null : (
            <Button className="mt-3" size="sm" variant="secondary" onClick={() => window.location.reload()}>
              {t.common.retry}
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
