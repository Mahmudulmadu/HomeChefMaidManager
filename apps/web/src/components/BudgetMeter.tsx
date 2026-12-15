"use client";

// Budget figures: the meter (spent against a limit) and the status label.
// Severity colours were checked with the palette validator: the three levels stay apart for
// colour-blind readers (ΔE ≥ 20). Amber is below 3:1 on white, so a status is always shown as
// an icon and a word, never by colour alone.
import { AlertOctagon, AlertTriangle, CheckCircle2, CircleDashed, TrendingUp, type LucideIcon } from "lucide-react";
import type { BudgetStatus } from "@/lib/types";
import { t } from "@/lib/strings";
import { cx } from "./ui";

type Severity = "ok" | "warn" | "bad" | "none";

/** Fill = what is spent; projected = a lighter step of the same ramp; track = the lightest step (the budget). */
const SEVERITY: Record<Severity, { fill: string; projected: string; track: string }> = {
  ok: { fill: "#23917c", projected: "#8fd3c3", track: "#dcf2ec" },
  warn: { fill: "#fbb315", projected: "#fdd98a", track: "#fdf1d2" },
  bad: { fill: "#dc3c3d", projected: "#f0a5a5", track: "#fae0e0" },
  none: { fill: "#a8a29e", projected: "#d6d3d1", track: "#f0eeec" },
};

function severityOf(status: BudgetStatus): Severity {
  if (status === "over") return "bad";
  if (status === "near" || status === "pace") return "warn";
  return status === "ok" ? "ok" : "none";
}

const STATUS_ICON: Record<BudgetStatus, { Icon: LucideIcon; colour: string }> = {
  over: { Icon: AlertOctagon, colour: "text-[#dc3c3d]" },
  pace: { Icon: TrendingUp, colour: "text-amber-600" },
  near: { Icon: AlertTriangle, colour: "text-amber-600" },
  ok: { Icon: CheckCircle2, colour: "text-brand-600" },
  no_limit: { Icon: CircleDashed, colour: "text-stone-400" },
};

/** The status as icon + words (text stays in the text colour). */
export function StatusLabel({ status, className }: { status: BudgetStatus; className?: string }) {
  const { Icon, colour } = STATUS_ICON[status];
  return (
    <span className={cx("inline-flex items-center gap-1 text-sm text-stone-700", className)}>
      <Icon className={cx("h-4 w-4 shrink-0", colour)} aria-hidden />
      {t.budget.status[status]}
    </span>
  );
}

/** An insight's level as an icon (the sentence beside it says what it is). */
export function LevelIcon({ level }: { level: "bad" | "warn" | "info" }) {
  const status: BudgetStatus = level === "bad" ? "over" : level === "warn" ? "pace" : "ok";
  const { Icon, colour } = level === "info" ? { Icon: CheckCircle2, colour: "text-stone-400" } : STATUS_ICON[status];
  return <Icon className={cx("mt-0.5 h-5 w-5 shrink-0", colour)} aria-hidden />;
}

/**
 * Spent against a limit. The light track is the budget; past it (over budget) the fill runs on and a dashed
 * marker shows where the budget ends. A lighter step shows where this month is heading (projected).
 */
export function Meter({
  spent,
  limit,
  projected,
  status,
  label,
  size = "md",
}: {
  spent: number;
  limit: number | null;
  projected: number | null;
  status: BudgetStatus;
  label: string;
  size?: "md" | "lg";
}) {
  const colours = SEVERITY[severityOf(status)];
  const top = Math.max(limit ?? 0, spent, projected ?? 0, 1);
  const at = (value: number) => Math.min(100, (value / top) * 100);
  const limitAt = limit ? at(limit) : 100;
  const spentAt = at(spent);
  const projectedAt = projected !== null && projected > spent ? at(projected) : null;
  return (
    <div role="img" aria-label={label} className={cx("relative w-full", size === "lg" ? "h-3" : "h-2")}>
      <div className="absolute inset-0 overflow-hidden rounded-full">
        <div className="absolute inset-y-0 left-0 rounded-full" style={{ width: `${limitAt}%`, background: colours.track }} />
        {projectedAt !== null ? (
          // a 2px surface gap separates it from the spent part
          <div
            className="absolute inset-y-0 rounded-r-full border-l-2 border-white"
            style={{ left: `${spentAt}%`, width: `${projectedAt - spentAt}%`, background: colours.projected }}
          />
        ) : null}
        {spent > 0 ? (
          <div className="absolute inset-y-0 left-0 rounded-full" style={{ width: `${Math.max(spentAt, 1.5)}%`, background: colours.fill }} />
        ) : null}
      </div>
      {limit && limitAt < 100 ? (
        <div className="absolute -inset-y-1.5 border-l-[1.5px] border-dashed border-stone-500" style={{ left: `${limitAt}%` }} />
      ) : null}
    </div>
  );
}
