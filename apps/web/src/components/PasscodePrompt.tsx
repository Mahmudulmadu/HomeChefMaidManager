"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Lock } from "lucide-react";
import { PASSCODE_EVENT, setPasscode } from "@/lib/api";
import { t } from "@/lib/strings";
import { Button, inputClass } from "./ui";

/** Appears when the API answers 401 passcode_required; stores the code in localStorage. */
export function PasscodePrompt() {
  const [open, setOpen] = useState(false);
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const show = () => setOpen(true);
    window.addEventListener(PASSCODE_EVENT, show);
    return () => window.removeEventListener(PASSCODE_EVENT, show);
  }, []);

  useEffect(() => {
    if (open) inputRef.current?.focus();
  }, [open]);

  if (!open) return null;

  function submit(e: FormEvent) {
    e.preventDefault();
    const code = value.trim();
    if (!code) {
      setError(t.passcode.wrong);
      return;
    }
    setPasscode(code);
    window.location.reload();
  }

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-stone-900/40 p-4 sm:items-center">
      <div role="dialog" aria-modal="true" aria-labelledby="passcode-title" className="w-full max-w-sm rounded-2xl bg-white p-5 shadow-xl">
        <h2 id="passcode-title" className="flex items-center gap-2 text-lg font-semibold text-stone-900">
          <Lock className="h-5 w-5 text-brand-600" aria-hidden />
          {t.passcode.title}
        </h2>
        <p className="mt-2 text-sm text-stone-600">{t.passcode.body}</p>
        <form onSubmit={submit} className="mt-4 space-y-3">
          <label htmlFor="passcode-input" className="block text-sm font-medium text-stone-700">
            {t.passcode.label}
          </label>
          <input
            ref={inputRef}
            id="passcode-input"
            type="password"
            autoComplete="current-password"
            className={inputClass}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            aria-invalid={error ? true : undefined}
            aria-describedby={error ? "passcode-error" : undefined}
          />
          {error ? (
            <p id="passcode-error" role="alert" className="text-sm text-red-700">
              {error}
            </p>
          ) : null}
          <div className="flex gap-3">
            <Button type="submit" className="flex-1">
              {t.passcode.submit}
            </Button>
            <Button variant="secondary" onClick={() => setOpen(false)}>
              {t.common.cancel}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
