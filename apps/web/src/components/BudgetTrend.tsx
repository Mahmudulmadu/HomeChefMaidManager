"use client";

// Monthly totals as columns: the 3 months before, then this month (still running, a lighter step).
// One hue, value on each cap, the budget as a dashed reference line named in the legend,
// a tooltip on hover and keyboard focus, and the same numbers in a table for screen readers.
import { useState } from "react";
import type { MonthTotal } from "@/lib/types";
import { formatMoney, formatMoneyShort } from "@/lib/money";
import { monthLabel } from "@/lib/dates";
import { t } from "@/lib/strings";
import { cx } from "./ui";

const FULL = "#23917c";
const RUNNING = "#8fd3c3";

function shortMonth(month: string): string {
  return monthLabel(month).split(" ")[0].slice(0, 3);
}

export function BudgetTrend({
  trend,
  limit,
  currency,
  current,
}: {
  trend: MonthTotal[];
  limit: number | null;
  currency: string;
  /** The last month is still running. */
  current: boolean;
}) {
  const [active, setActive] = useState<number | null>(null);
  const top = Math.max(...trend.map((p) => p.total_spent_minor), limit ?? 0, 1) * 1.18; // headroom for cap labels
  const at = (value: number) => (value / top) * 100;
  const last = trend.length - 1;

  return (
    <figure>
      <div className="relative h-40" onMouseLeave={() => setActive(null)}>
        <div className="absolute inset-x-0 bottom-0 border-b border-stone-300" />
        <div className="absolute inset-0 flex">
          {trend.map((p, i) => {
            const running = current && i === last;
            const label = `${monthLabel(p.month)}: ${formatMoney(p.total_spent_minor, currency)}${running ? ` ${t.budget.sofar}` : ""}`;
            return (
              <div
                key={p.month}
                tabIndex={0}
                aria-label={label}
                onMouseEnter={() => setActive(i)}
                onFocus={() => setActive(i)}
                onBlur={() => setActive(null)}
                className="relative flex flex-1 flex-col items-center justify-end rounded-md outline-offset-0"
              >
                <span className="mb-1 whitespace-nowrap text-xs font-medium tabular-nums text-stone-700">
                  {formatMoneyShort(p.total_spent_minor, currency)}
                  {running ? <span className="font-normal text-stone-500"> {t.budget.sofar}</span> : null}
                </span>
                <div
                  className={cx("w-6 rounded-t transition-opacity", active !== null && active !== i && "opacity-60")}
                  style={{ height: `${Math.max(at(p.total_spent_minor), 0.8)}%`, background: running ? RUNNING : FULL }}
                />
                {active === i ? (
                  <div
                    role="tooltip"
                    className={cx(
                      "pointer-events-none absolute top-0 z-10 whitespace-nowrap rounded-lg border border-stone-200 bg-white px-3 py-2 text-left shadow-md",
                      i === 0 ? "left-0" : i === last ? "right-0" : "left-1/2 -translate-x-1/2",
                    )}
                  >
                    <p className="font-semibold tabular-nums text-stone-900">{formatMoney(p.total_spent_minor, currency)}</p>
                    <p className="text-xs text-stone-600">
                      {monthLabel(p.month)}
                      {running ? ` (${t.budget.sofar})` : ""}
                    </p>
                    {limit ? <p className="text-xs text-stone-600">{t.budget.ofBudget(formatMoney(limit, currency))}</p> : null}
                  </div>
                ) : null}
              </div>
            );
          })}
        </div>
        {limit ? (
          <div className="pointer-events-none absolute inset-x-0 border-t-[1.5px] border-dashed border-stone-500" style={{ bottom: `${at(limit)}%` }} />
        ) : null}
      </div>
      <div className="mt-1 flex" aria-hidden>
        {trend.map((p) => (
          <span key={p.month} className="flex-1 text-center text-xs text-stone-500">
            {shortMonth(p.month)}
          </span>
        ))}
      </div>
      <figcaption className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-stone-600">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-sm" style={{ background: FULL }} aria-hidden />
          {t.budget.fullMonth}
        </span>
        {current ? (
          <span className="inline-flex items-center gap-1.5">
            <span className="h-3 w-3 rounded-sm" style={{ background: RUNNING }} aria-hidden />
            {t.budget.spent} ({t.budget.sofar})
          </span>
        ) : null}
        {limit ? (
          <span className="inline-flex items-center gap-1.5">
            <span className="w-4 border-t-[1.5px] border-dashed border-stone-500" aria-hidden />
            {t.budget.budgetMarker} {formatMoney(limit, currency)}
          </span>
        ) : null}
      </figcaption>
      <table className="sr-only">
        <caption>{t.budget.trendTable}</caption>
        <thead>
          <tr>
            <th scope="col">{t.budget.month}</th>
            <th scope="col">{t.budget.spent}</th>
          </tr>
        </thead>
        <tbody>
          {trend.map((p, i) => (
            <tr key={p.month}>
              <th scope="row">{monthLabel(p.month)}</th>
              <td>
                {formatMoney(p.total_spent_minor, currency)}
                {current && i === last ? ` (${t.budget.sofar})` : ""}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
