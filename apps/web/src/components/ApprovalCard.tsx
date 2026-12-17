"use client";

import { useState } from "react";
import { BookMarked, CalendarDays, Check, PartyPopper, ShieldAlert, ShieldCheck, Trash2, Wallet, X } from "lucide-react";
import * as api from "@/lib/api";
import type {
  ApprovalCard as Card,
  EventPlanDetails,
  GroceryLine,
  MealEntry,
  MealPlanDetails,
  MemoryDetails,
  PayBreakdown as PayData,
  PlanTask,
} from "@/lib/types";
import { isEventPlanDetails, isMealPlanDetails, isMemoryDetails } from "@/lib/types";
import { formatMoney } from "@/lib/money";
import { formatQty } from "@/lib/units";
import { formatDateTime, formatLongDay } from "@/lib/dates";
import { t } from "@/lib/strings";
import { Button, Pill, cx } from "./ui";
import { PayBreakdown } from "./PayBreakdown";

const SLOT_ORDER = { breakfast: 0, lunch: 1, dinner: 2 } as const;

function groupByDate(meals: MealEntry[]): [string, MealEntry[]][] {
  const map = new Map<string, MealEntry[]>();
  for (const m of [...meals].sort((a, b) => a.date.localeCompare(b.date) || SLOT_ORDER[a.slot] - SLOT_ORDER[b.slot])) {
    map.set(m.date, [...(map.get(m.date) ?? []), m]);
  }
  return [...map.entries()];
}

export function MealList({ meals }: { meals: MealEntry[] }) {
  return (
    <div className="space-y-4">
      {groupByDate(meals).map(([date, entries]) => (
        <div key={date}>
          <h4 className="text-sm font-semibold uppercase tracking-wide text-stone-500">{formatLongDay(date)}</h4>
          <ul className="mt-2 space-y-2">
            {entries.map((m) => (
              <li key={`${m.date}-${m.slot}-${m.recipe_id}`} className="rounded-xl bg-stone-50 p-3">
                <p className="flex flex-wrap items-baseline gap-x-2">
                  <span className="text-sm font-medium text-brand-700">{t.slots[m.slot] ?? m.slot}</span>
                  <span className="font-medium text-stone-900">{m.recipe_name}</span>
                  <span className="text-sm text-stone-500">· {t.approval.servings(m.servings)}</span>
                </p>
                {m.why ? <p className="mt-1 text-sm text-stone-600">{m.why}</p> : null}
                {m.uses_expiring.length > 0 ? (
                  <p className="mt-1 text-sm text-amber-900">
                    {t.approval.uses}: {m.uses_expiring.join(", ")}
                  </p>
                ) : null}
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

function AllergyCheckBox({ check }: { check: { ok: boolean; notes: string[] } }) {
  return (
    <section
      className={cx(
        "rounded-xl border p-3",
        check.ok ? "border-emerald-200 bg-emerald-50 text-emerald-900" : "border-red-300 bg-red-50 text-red-900",
      )}
    >
      <h4 className="flex items-center gap-2 font-medium">
        {check.ok ? <ShieldCheck className="h-5 w-5" aria-hidden /> : <ShieldAlert className="h-5 w-5" aria-hidden />}
        {check.ok ? t.approval.allergyOk : t.approval.allergyBad}
      </h4>
      {check.notes.length > 0 ? (
        <ul className="mt-1 list-disc pl-6 text-sm">
          {check.notes.map((n, i) => (
            <li key={i}>{n}</li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}

function GroceryTable({ lines, totalMinor, currency }: { lines: GroceryLine[]; totalMinor: number; currency: string }) {
  return (
    <section>
      <h4 className="font-medium text-stone-800">{t.approval.grocery}</h4>
      {lines.length === 0 ? (
        <p className="mt-1 text-sm text-stone-600">{t.approval.noGrocery}</p>
      ) : (
        <table className="mt-2 w-full text-left text-sm">
          <caption className="sr-only">{t.approval.grocery}</caption>
          <tbody className="divide-y divide-stone-100">
            {lines.map((g, i) => (
              <tr key={`${g.name}-${i}`}>
                <th scope="row" className="py-1.5 pr-2 font-normal capitalize text-stone-800">
                  {g.name}
                </th>
                <td className="py-1.5 pr-2 text-stone-600 tabular-nums">
                  {formatQty(g.quantity, g.unit)}
                </td>
                <td className="py-1.5 text-right tabular-nums text-stone-800">{formatMoney(g.est_price_minor, currency)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className="border-t border-stone-300">
              <th scope="row" colSpan={2} className="pt-2 font-semibold text-stone-900">
                {t.approval.estimatedTotal}
              </th>
              <td className="pt-2 text-right font-semibold tabular-nums text-stone-900">{formatMoney(totalMinor, currency)}</td>
            </tr>
          </tfoot>
        </table>
      )}
    </section>
  );
}

function Notes({ notes }: { notes: string | null }) {
  return notes ? (
    <p className="text-sm text-stone-600">
      <span className="font-medium">{t.approval.notes}:</span> {notes}
    </p>
  ) : null;
}

function MealPlanBody({ d }: { d: MealPlanDetails }) {
  return (
    <div className="space-y-5">
      <p className="flex items-center gap-2 text-sm text-stone-600">
        <CalendarDays className="h-4 w-4" aria-hidden />
        {formatLongDay(d.from_date)} – {formatLongDay(d.to_date)}
      </p>
      <section>
        <h4 className="sr-only">{t.approval.meals}</h4>
        <MealList meals={d.meals} />
      </section>
      <AllergyCheckBox check={d.allergy_check} />
      <GroceryTable lines={d.grocery} totalMinor={d.grocery_total_minor} currency={d.currency} />
      <Notes notes={d.notes} />
    </div>
  );
}

function groupByDue(tasks: PlanTask[]): [string, PlanTask[]][] {
  const map = new Map<string, PlanTask[]>();
  for (const task of [...tasks].sort((a, b) => a.due_date.localeCompare(b.due_date) || a.time.localeCompare(b.time))) {
    map.set(task.due_date, [...(map.get(task.due_date) ?? []), task]);
  }
  return [...map.entries()];
}

/** An event's prep plan: when and who, the menu (sized for members + guests), the allergy check and the shopping. */
function EventPlanBody({ d }: { d: EventPlanDetails }) {
  return (
    <div className="space-y-5">
      <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-stone-600">
        <CalendarDays className="h-4 w-4" aria-hidden />
        <span>
          {formatLongDay(d.event_date)}
          {d.event_time ? `, ${d.event_time}` : ""}
        </span>
        {d.guests > 0 ? <span>· {t.approval.guests(d.guests)}</span> : null}
        {d.guest_allergies.map((a) => (
          <Pill key={a} tone="warn">
            {t.events.guestAllergy}: {t.events.allergens[a] ?? a}
          </Pill>
        ))}
      </p>
      <section>
        <h4 className="font-medium text-stone-800">{t.approval.checklist}</h4>
        <div className="mt-2 space-y-3">
          {groupByDue(d.checklist).map(([due, items]) => (
            <div key={due}>
              <h5 className="text-sm font-semibold uppercase tracking-wide text-stone-500">{formatLongDay(due)}</h5>
              <ul className="mt-1 divide-y divide-stone-100">
                {items.map((c, i) => (
                  <li key={`${c.title}-${i}`} className="flex items-start justify-between gap-3 py-1.5 text-sm">
                    <span>
                      <span className="mr-2 tabular-nums text-stone-500">{c.time}</span>
                      <span className="text-stone-900">{c.title}</span>
                    </span>
                    <Pill tone={c.assignee === "staff" ? "brand" : "neutral"}>{c.assignee_label}</Pill>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>
      {d.menu.length > 0 ? (
        <section>
          <h4 className="font-medium text-stone-800">{t.approval.menu}</h4>
          <ul className="mt-2 space-y-2">
            {d.menu.map((m) => (
              <li key={m.recipe_id} className="rounded-xl bg-stone-50 p-3">
                <span className="font-medium text-stone-900">{m.recipe_name}</span>
                <span className="text-sm text-stone-500">
                  {" "}
                  · {t.approval.servings(m.servings)} · {t.sathi.minutes(m.minutes)}
                </span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      {d.extras.length > 0 ? (
        <p className="text-sm text-stone-600">
          <span className="font-medium">{t.approval.extras}:</span> {d.extras.join(", ")}
        </p>
      ) : null}
      <AllergyCheckBox check={d.allergy_check} />
      <GroceryTable lines={d.grocery} totalMinor={d.grocery_total_minor} currency={d.currency} />
      <Notes notes={d.notes} />
    </div>
  );
}

/** The memory text is the card's title; the body only names its type. */
function MemoryBody({ d }: { d: MemoryDetails }) {
  return (
    <p className="text-sm text-stone-600">
      {t.memory.category}: <Pill tone="brand">{t.memory.categories[d.category] ?? d.category}</Pill>
    </p>
  );
}

/**
 * A proposal the human approves or rejects. Rendered from the card's
 * structured details, never from model text.
 */
export function ApprovalCard({ card: initial, onDecided }: { card: Card; onDecided?: (card: Card) => void }) {
  const [card, setCard] = useState(initial);
  const [sending, setSending] = useState<"approve" | "reject" | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function decide(action: "approve" | "reject") {
    setSending(action);
    setError(null);
    try {
      const next = action === "approve" ? await api.approveCard(card.id) : await api.rejectCard(card.id);
      setCard(next);
      onDecided?.(next);
      if (action === "approve") api.notifyDataChanged(); // e.g. an event plan fills the checklists
    } catch (err) {
      setError(api.errorText(err));
    } finally {
      setSending(null);
    }
  }

  const meal = isMealPlanDetails(card);
  const memory = isMemoryDetails(card);
  const forget = memory && (card.details as MemoryDetails).action === "forget";
  const event = isEventPlanDetails(card);
  const pay = !meal && !memory && !event;
  const tone = card.status === "approved" ? "good" : card.status === "rejected" ? "bad" : "warn";
  const Icon = meal ? CalendarDays : forget ? Trash2 : memory ? BookMarked : event ? PartyPopper : Wallet;
  const kindLabel = meal
    ? t.approval.mealPlan
    : forget
      ? t.approval.forgetMemory
      : memory
        ? t.approval.memory
        : event
          ? t.approval.eventPlan
          : t.approval.pay;
  const titleId = `approval-${card.id}-title`;

  return (
    <article aria-labelledby={titleId} className="overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm">
      <header className="flex flex-wrap items-start justify-between gap-2 border-b border-stone-100 bg-brand-50/60 px-4 py-3">
        <div className="flex items-start gap-2">
          <Icon className="mt-0.5 h-5 w-5 text-brand-700" aria-hidden />
          <div>
            <p className="text-xs font-medium uppercase tracking-wide text-brand-700">{kindLabel}</p>
            <h3 id={titleId} className="font-semibold text-stone-900">
              {card.title}
            </h3>
          </div>
        </div>
        <Pill tone={tone}>{t.approval.status[card.status] ?? card.status}</Pill>
      </header>
      <div className="space-y-4 px-4 py-4">
        {card.summary ? <p className="text-stone-700">{card.summary}</p> : null}
        {meal ? <MealPlanBody d={card.details as MealPlanDetails} /> : null}
        {memory ? <MemoryBody d={card.details as MemoryDetails} /> : null}
        {event ? <EventPlanBody d={card.details as EventPlanDetails} /> : null}
        {pay ? <PayBreakdown data={card.details as PayData} /> : null}
        {pay ? <p className="text-xs text-stone-500">{t.approval.noMoney}</p> : null}
        {error ? (
          <p role="alert" className="rounded-lg bg-red-50 p-2 text-sm text-red-800">
            {error}
          </p>
        ) : null}
        <p className="text-xs text-stone-500" aria-live="polite">
          {card.decided_at
            ? `${t.approval.decided} ${formatDateTime(card.decided_at)}`
            : `${t.approval.created} ${formatDateTime(card.created_at)}`}
        </p>
      </div>
      {card.status === "pending" ? (
        <footer className="flex gap-3 border-t border-stone-100 px-4 py-3">
          <Button className="flex-1" onClick={() => decide("approve")} disabled={sending !== null} busy={sending === "approve"}>
            {sending === "approve" ? null : <Check className="h-4 w-4" aria-hidden />}
            {sending === "approve" ? t.approval.sendingApprove : t.common.approve}
          </Button>
          <Button
            className="flex-1"
            variant="danger"
            onClick={() => decide("reject")}
            disabled={sending !== null}
            busy={sending === "reject"}
          >
            {sending === "reject" ? null : <X className="h-4 w-4" aria-hidden />}
            {sending === "reject" ? t.approval.sendingReject : t.common.reject}
          </Button>
        </footer>
      ) : null}
    </article>
  );
}
