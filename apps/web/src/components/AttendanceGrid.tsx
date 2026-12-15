"use client";

import { useState } from "react";
import type { AttendanceDay, AttendanceStatus } from "@/lib/types";
import { ATTENDANCE_STATUSES } from "@/lib/types";
import { dayOfMonth, formatLongDay, weekdayIndex } from "@/lib/dates";
import { t } from "@/lib/strings";
import { Button, cx } from "./ui";

export const STATUS_STYLE: Record<AttendanceStatus, string> = {
  present: "bg-emerald-50 border-emerald-300 text-emerald-900",
  absent: "bg-red-50 border-red-300 text-red-800",
  paid_leave: "bg-sky-50 border-sky-300 text-sky-900",
  unpaid_leave: "bg-orange-50 border-orange-300 text-orange-900",
  half_day: "bg-amber-50 border-amber-300 text-amber-900",
  day_off: "bg-stone-100 border-stone-300 text-stone-700",
};

/**
 * Month calendar (Monday first). Tap a day to choose one of the 6 statuses
 * or clear it. Unrecorded days show "—" and count as present.
 */
export function AttendanceGrid({
  days,
  today,
  onChange,
}: {
  days: AttendanceDay[];
  today: string;
  onChange: (date: string, status: AttendanceStatus | null) => Promise<void>;
}) {
  const [selected, setSelected] = useState<string | null>(null);
  const [saving, setSaving] = useState<AttendanceStatus | "clear" | null>(null);
  const [error, setError] = useState<string | null>(null);

  if (days.length === 0) return null;
  const lead = weekdayIndex(days[0].date);
  const current = days.find((d) => d.date === selected) ?? null;

  async function choose(status: AttendanceStatus | null) {
    if (!selected) return;
    setSaving(status ?? "clear");
    setError(null);
    try {
      await onChange(selected, status);
      setSelected(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : t.common.genericError);
    } finally {
      setSaving(null);
    }
  }

  return (
    <div>
      <div className="grid grid-cols-7 gap-1 sm:gap-1.5">
        <div aria-hidden className="contents">
          {t.weekdaysShort.map((w) => (
            <div key={w} className="pb-1 text-center text-xs font-medium text-stone-500">
              {w}
            </div>
          ))}
        </div>
        <div className="contents">
          {Array.from({ length: lead }, (_, i) => (
            <div key={`lead-${i}`} aria-hidden />
          ))}
          {days.map((d) => {
            const label = d.status ? t.attendance[d.status] : t.notRecorded;
            const isToday = d.date === today;
            const isSelected = d.date === selected;
            return (
              <div key={d.date}>
                <button
                  type="button"
                  onClick={() => setSelected(isSelected ? null : d.date)}
                  aria-pressed={isSelected}
                  aria-label={`${formatLongDay(d.date)}: ${label}${d.note ? `. ${d.note}` : ""}`}
                  className={cx(
                    "flex aspect-square w-full flex-col items-center justify-center rounded-lg border text-sm sm:rounded-xl",
                    d.status ? STATUS_STYLE[d.status] : "border-stone-200 bg-white text-stone-500",
                    d.date > today && "opacity-60",
                    isToday && "ring-2 ring-brand-500 ring-offset-1",
                    isSelected && "outline outline-2 outline-stone-900",
                  )}
                >
                  <span className="font-medium text-stone-900">{dayOfMonth(d.date)}</span>
                  <span className="text-[11px] leading-tight">{d.status ? t.attendanceShort[d.status] : "—"}</span>
                </button>
              </div>
            );
          })}
        </div>
      </div>

      {current ? (
        <div role="group" aria-labelledby="att-picker-title" className="mt-4 rounded-xl border border-stone-200 bg-stone-50 p-3">
          <p id="att-picker-title" className="font-medium text-stone-900">
            {t.staff.chooseStatus(formatLongDay(current.date))}
          </p>
          <p className="text-sm text-stone-600">{current.status ? t.attendance[current.status] : t.notRecorded}</p>
          <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
            {ATTENDANCE_STATUSES.map((s) => (
              <button
                key={s}
                type="button"
                disabled={saving !== null}
                aria-pressed={current.status === s}
                onClick={() => choose(s)}
                className={cx(
                  "min-h-11 rounded-xl border px-3 text-sm font-medium disabled:opacity-60",
                  STATUS_STYLE[s],
                  current.status === s && "ring-2 ring-stone-900",
                )}
              >
                {saving === s ? t.common.saving : `${t.attendanceShort[s]} · ${t.attendance[s]}`}
              </button>
            ))}
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button variant="secondary" size="sm" disabled={saving !== null} busy={saving === "clear"} onClick={() => choose(null)}>
              {t.staff.clear}
            </Button>
            <Button variant="ghost" size="sm" onClick={() => setSelected(null)}>
              {t.common.cancel}
            </Button>
          </div>
          {error ? (
            <p role="alert" className="mt-2 text-sm text-red-700">
              {error}
            </p>
          ) : null}
        </div>
      ) : null}

      <ul className="mt-4 flex flex-wrap gap-2 text-xs" aria-label="Legend">
        {ATTENDANCE_STATUSES.map((s) => (
          <li key={s} className={cx("rounded-md border px-2 py-1", STATUS_STYLE[s])}>
            {t.attendanceShort[s]} = {t.attendance[s]}
          </li>
        ))}
        <li className="rounded-md border border-stone-200 bg-white px-2 py-1 text-stone-600">— = {t.notRecorded}</li>
      </ul>
    </div>
  );
}
