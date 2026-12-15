"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { CalendarHeart, ChevronDown, MessageCircle, ShieldAlert, Trash2 } from "lucide-react";
import * as api from "@/lib/api";
import { ALLERGENS, EVENT_KINDS } from "@/lib/types";
import type { Assignee, CalendarEvent, EventKind, EventTask } from "@/lib/types";
import { useApi, useReloadOnDataChange } from "@/lib/useApi";
import { dayOfMonth, formatDay, formatLongDay } from "@/lib/dates";
import { t } from "@/lib/strings";
import { Button, Card, EmptyState, ErrorState, Field, Loading, Pill, SectionTitle, cx, inputClass } from "@/components/ui";

const FOOD_KINDS: EventKind[] = ["guests", "birthday"];

function whenText(e: CalendarEvent): string {
  if (e.days_until === 0) return t.events.today;
  if (e.days_until === 1) return t.events.tomorrow;
  return t.events.inDays(e.days_until);
}

function needsFood(e: CalendarEvent): boolean {
  return FOOD_KINDS.includes(e.kind) || e.guests > 0;
}

function DateBadge({ iso }: { iso: string }) {
  return (
    <span aria-hidden className="flex w-14 shrink-0 flex-col items-center rounded-xl border border-brand-200 bg-brand-50 py-1.5 text-brand-800">
      <span className="text-xs font-medium uppercase">{formatDay(iso, { weekday: "short" })}</span>
      <span className="text-xl font-semibold leading-tight tabular-nums">{dayOfMonth(iso)}</span>
      <span className="text-xs uppercase">{formatDay(iso, { month: "short" })}</span>
    </span>
  );
}

function ErrorLine({ message }: { message: string | null }) {
  return message ? (
    <p role="alert" className="text-sm text-red-700">
      {message}
    </p>
  ) : null;
}

function AddEventForm({ today, onAdded }: { today: string | undefined; onAdded: () => void }) {
  const [title, setTitle] = useState("");
  const [date, setDate] = useState(today ?? "");
  const [time, setTime] = useState("");
  const [kind, setKind] = useState<EventKind>("guests");
  const [guests, setGuests] = useState("0");
  const [allergies, setAllergies] = useState<string[]>([]);
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function toggleAllergy(a: string) {
    setAllergies((cur) => (cur.includes(a) ? cur.filter((x) => x !== a) : [...cur, a]));
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!title.trim() || !date) return;
    setSaving(true);
    setError(null);
    try {
      await api.createEvent({
        title: title.trim(), date, time, kind, guests: Math.max(0, Math.min(50, Number(guests) || 0)),
        guest_allergies: allergies, notes: notes.trim(),
      });
      onAdded();
    } catch (err) {
      setError(api.errorText(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} aria-labelledby="add-event-title" className="mb-4 space-y-3 rounded-xl bg-stone-50 p-4">
      <h3 id="add-event-title" className="font-semibold text-stone-900">
        {t.events.addTitle}
      </h3>
      <Field label={t.events.name} htmlFor="event-title">
        <input id="event-title" className={inputClass} value={title} maxLength={80} required
          placeholder={t.events.namePlaceholder} onChange={(e) => setTitle(e.target.value)} />
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label={t.events.date} htmlFor="event-date">
          <input id="event-date" type="date" className={inputClass} value={date} min={today} required onChange={(e) => setDate(e.target.value)} />
        </Field>
        <Field label={t.events.time} htmlFor="event-time">
          <input id="event-time" type="time" className={inputClass} value={time} onChange={(e) => setTime(e.target.value)} />
        </Field>
        <Field label={t.events.kind} htmlFor="event-kind">
          <select id="event-kind" className={inputClass} value={kind} onChange={(e) => setKind(e.target.value as EventKind)}>
            {EVENT_KINDS.map((k) => (
              <option key={k} value={k}>
                {t.events.kinds[k]}
              </option>
            ))}
          </select>
        </Field>
        <Field label={t.events.guests} htmlFor="event-guests" help={t.events.guestsHelp}>
          <input id="event-guests" type="number" inputMode="numeric" min={0} max={50} className={inputClass} value={guests}
            onChange={(e) => setGuests(e.target.value)} />
        </Field>
      </div>
      <fieldset>
        <legend className="block text-sm font-medium text-stone-700">{t.events.guestAllergies}</legend>
        <p className="text-xs text-stone-500">{t.events.guestAllergiesHelp}</p>
        <div className="mt-1.5 flex flex-wrap gap-1.5">
          {ALLERGENS.map((a) => (
            <button key={a} type="button" aria-pressed={allergies.includes(a)} onClick={() => toggleAllergy(a)}
              className={cx("min-h-9 rounded-lg border px-2.5 text-sm font-medium",
                allergies.includes(a) ? "border-amber-600 bg-amber-100 text-amber-900" : "border-stone-300 bg-white text-stone-700 hover:bg-stone-100")}>
              {t.events.allergens[a]}
            </button>
          ))}
        </div>
      </fieldset>
      <Field label={t.events.notes} htmlFor="event-notes" help={t.events.notesHelp}>
        <input id="event-notes" className={inputClass} value={notes} maxLength={300} onChange={(e) => setNotes(e.target.value)} />
      </Field>
      <ErrorLine message={error} />
      <Button type="submit" busy={saving} disabled={saving || !title.trim() || !date}>
        {t.events.addButton}
      </Button>
    </form>
  );
}

function AddPrepTask({ event, today, onAdded }: { event: CalendarEvent; today: string; onAdded: () => void }) {
  const [title, setTitle] = useState("");
  const [due, setDue] = useState(event.date);
  const [time, setTime] = useState("10:00");
  const [who, setWho] = useState<Assignee>("family");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const id = (name: string) => `prep-${name}-${event.id}`;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    setSaving(true);
    setError(null);
    try {
      await api.addEventTask(event.id, { title: title.trim(), due_date: due, time, assignee: who });
      setTitle("");
      onAdded();
    } catch (err) {
      setError(api.errorText(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} aria-labelledby={id("form")} className="space-y-3 rounded-xl bg-stone-50 p-3">
      <h5 id={id("form")} className="text-sm font-semibold text-stone-900">
        {t.events.addTask}
      </h5>
      <Field label={t.events.taskTitle} htmlFor={id("title")}>
        <input id={id("title")} className={inputClass} value={title} maxLength={80} required
          placeholder={t.events.taskPlaceholder} onChange={(e) => setTitle(e.target.value)} />
      </Field>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        <Field label={t.events.due} htmlFor={id("due")}>
          <input id={id("due")} type="date" className={inputClass} value={due} min={today || undefined} max={event.date} required
            onChange={(e) => setDue(e.target.value)} />
        </Field>
        <Field label={t.tasks.time} htmlFor={id("time")}>
          <input id={id("time")} type="time" className={inputClass} value={time} required onChange={(e) => setTime(e.target.value)} />
        </Field>
        <div className="col-span-2 sm:col-span-1">
          <Field label={t.events.who} htmlFor={id("who")}>
            <select id={id("who")} className={inputClass} value={who} onChange={(e) => setWho(e.target.value as Assignee)}>
              <option value="family">{t.events.family}</option>
              <option value="staff">{t.events.staff}</option>
            </select>
          </Field>
        </div>
      </div>
      {who === "staff" ? <p className="text-xs text-stone-500">{t.events.staffHelp}</p> : null}
      <ErrorLine message={error} />
      <Button type="submit" size="sm" busy={saving} disabled={saving || !title.trim()}>
        {t.events.addTaskButton}
      </Button>
    </form>
  );
}

function PrepChecklist({ event, onChanged }: { event: CalendarEvent; onChanged: () => void }) {
  // Optimistic ticks: shown at once, undone if the server refuses.
  const [ticks, setTicks] = useState<Record<number, boolean>>({});
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const isDone = (task: EventTask) => ticks[task.id] ?? task.done;

  async function toggle(task: EventTask) {
    const done = !isDone(task);
    setTicks((cur) => ({ ...cur, [task.id]: done }));
    setBusyId(task.id);
    setError(null);
    try {
      await api.setEventTaskDone(task.id, done);
      api.notifyDataChanged();
    } catch (err) {
      setTicks((cur) => ({ ...cur, [task.id]: !done }));
      setError(api.errorText(err));
    } finally {
      setBusyId(null);
    }
  }

  async function remove(task: EventTask) {
    if (!window.confirm(t.events.removeTaskConfirm(task.title))) return;
    setError(null);
    try {
      await api.deleteEventTask(task.id);
      api.notifyDataChanged();
      onChanged();
    } catch (err) {
      setError(api.errorText(err));
    }
  }

  const days = [...new Set(event.tasks.map((task) => task.due_date))];
  return (
    <section aria-label={t.events.checklist}>
      <h4 className="font-medium text-stone-800">{t.events.checklist}</h4>
      <ErrorLine message={error} />
      {event.tasks.length === 0 ? <p className="mt-1 text-sm text-stone-600">{t.events.checklistEmpty}</p> : null}
      <div className="mt-2 space-y-3">
        {days.map((day) => (
          <div key={day}>
            <h5 className="text-xs font-semibold uppercase tracking-wide text-stone-500">{formatLongDay(day)}</h5>
            <ul className="divide-y divide-stone-100">
              {event.tasks.filter((task) => task.due_date === day).map((task) => {
                const inputId = `prep-task-${task.id}`;
                const done = isDone(task);
                return (
                  <li key={task.id} className="flex items-start gap-3 py-2">
                    <input id={inputId} type="checkbox" checked={done} disabled={busyId === task.id} onChange={() => toggle(task)}
                      aria-label={t.events.markDone(task.title)} className="mt-1 h-5 w-5 shrink-0 rounded border-stone-300 accent-brand-600" />
                    <label htmlFor={inputId} className={cx("min-w-0 flex-1 cursor-pointer", done ? "text-stone-400 line-through" : "text-stone-900")}>
                      <span className="mr-2 tabular-nums text-stone-500">{task.time}</span>
                      {task.title}
                    </label>
                    <Pill tone={task.assignee === "staff" ? "brand" : "neutral"}>{task.assignee_label}</Pill>
                    <button type="button" onClick={() => remove(task)} aria-label={t.events.removeTask(task.title)}
                      className="rounded-lg p-1 text-stone-400 hover:bg-red-50 hover:text-red-700">
                      <Trash2 className="h-4 w-4" aria-hidden />
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}

function EventDetails({ id, event, today, onChanged }: { id: string; event: CalendarEvent; today: string; onChanged: () => void }) {
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function removeEvent() {
    if (!window.confirm(t.events.removeConfirm(event.title))) return;
    setDeleting(true);
    setError(null);
    try {
      await api.deleteEvent(event.id);
      api.notifyDataChanged();
      onChanged();
    } catch (err) {
      setError(api.errorText(err));
      setDeleting(false);
    }
  }

  const plan = event.plan;
  return (
    <div id={id} className="mt-3 space-y-4 rounded-xl border border-stone-100 p-3 sm:ml-[4.25rem]">
      {plan && plan.warnings.length > 0 ? (
        <div role="alert" className="rounded-xl border border-red-300 bg-red-50 p-3 text-sm text-red-900">
          <p className="flex items-center gap-2 font-medium">
            <ShieldAlert className="h-5 w-5" aria-hidden />
            {t.events.warning}
          </p>
          <ul className="mt-1 list-disc pl-6">
            {plan.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {event.notes ? <p className="text-sm text-stone-600">{event.notes}</p> : null}
      {plan && plan.menu.length > 0 ? (
        <section aria-label={t.events.menu}>
          <h4 className="font-medium text-stone-800">{t.events.menu}</h4>
          <ul className="mt-1 space-y-1 text-sm">
            {plan.menu.map((dish) => (
              <li key={dish.recipe_id}>
                <span className="font-medium text-stone-900">{dish.recipe_name}</span>
                <span className="text-stone-500"> · {t.approval.servings(dish.servings)} · {t.sathi.minutes(dish.minutes)}</span>
              </li>
            ))}
          </ul>
          {plan.extras.length > 0 ? (
            <p className="mt-1 text-sm text-stone-600">
              {t.events.alsoBuy}: {plan.extras.join(", ")}
            </p>
          ) : null}
        </section>
      ) : null}
      {/* Remounts when the server state changes, so optimistic ticks never hide a newer state. */}
      <PrepChecklist key={event.tasks.map((task) => `${task.id}:${task.done}`).join()} event={event} onChanged={onChanged} />
      {event.days_until >= 0 ? (
        <AddPrepTask event={event} today={today} onAdded={() => { api.notifyDataChanged(); onChanged(); }} />
      ) : null}
      <ErrorLine message={error} />
      <Button variant="danger" size="sm" busy={deleting} disabled={deleting} onClick={removeEvent}>
        <Trash2 className="h-4 w-4" aria-hidden />
        {t.events.remove}
      </Button>
    </div>
  );
}

function EventItem({ event, today, onChanged }: { event: CalendarEvent; today: string; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  const detailsId = `event-${event.id}-details`;
  const food = needsFood(event);
  return (
    <li className="py-3">
      <div className="flex items-start gap-3">
        <DateBadge iso={event.date} />
        <div className="min-w-0 flex-1">
          <h3 className="font-semibold text-stone-900">
            {event.title}
            <span className="sr-only">, {formatLongDay(event.date)}</span>
          </h3>
          <p className="text-sm text-stone-600">
            {whenText(event)}
            {event.time ? ` · ${event.time}` : ""} · {t.events.kinds[event.kind] ?? event.kind}
            {event.guests > 0 ? ` · ${t.events.guestsCount(event.guests)}` : ""}
          </p>
          <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
            {event.guest_allergies.map((a) => (
              <Pill key={a} tone="warn">
                {t.events.guestAllergy}: {t.events.allergens[a] ?? a}
              </Pill>
            ))}
            {event.plan ? (
              <Pill tone={event.plan.warnings.length > 0 ? "bad" : "good"}>{t.events.planApproved}</Pill>
            ) : food ? (
              <Pill>{t.events.planNone}</Pill>
            ) : null}
            {event.total > 0 ? (
              <Pill tone={event.done_count === event.total ? "good" : "neutral"}>{t.events.prep(event.done_count, event.total)}</Pill>
            ) : null}
          </div>
          {!event.plan && food ? (
            <Link prefetch={false} href={`/chat/?ask=${encodeURIComponent(t.events.planAsk(event.title))}`}
              className="mt-2 inline-flex items-center gap-1 text-sm font-medium text-brand-700 underline underline-offset-4">
              <MessageCircle className="h-4 w-4" aria-hidden />
              {t.events.planInChat}
            </Link>
          ) : null}
        </div>
        <Button variant="ghost" size="sm" aria-expanded={open} aria-controls={open ? detailsId : undefined}
          aria-label={t.events.details(event.title)} onClick={() => setOpen((o) => !o)}>
          <ChevronDown className={cx("h-5 w-5 transition-transform", open && "rotate-180")} aria-hidden />
        </Button>
      </div>
      {open ? <EventDetails id={detailsId} event={event} today={today} onChanged={onChanged} /> : null}
    </li>
  );
}

/** Home: the family calendar, with each event's plan status, prep checklist and the way to plan it in Chat. */
export function EventsCard({ today }: { today: string | undefined }) {
  const { data, error, loading, reload } = useApi(api.listEvents);
  const [adding, setAdding] = useState(false);
  useReloadOnDataChange(reload);

  return (
    <Card aria-labelledby="events-title">
      <SectionTitle
        id="events-title"
        action={
          <Button variant="ghost" size="sm" aria-expanded={adding} onClick={() => setAdding((a) => !a)}>
            {adding ? t.events.close : t.events.add}
          </Button>
        }
      >
        <span className="flex items-center gap-2">
          <CalendarHeart className="h-5 w-5 text-brand-600" aria-hidden />
          {t.events.title}
        </span>
      </SectionTitle>
      {adding ? (
        <AddEventForm
          today={today}
          onAdded={() => {
            setAdding(false);
            reload();
          }}
        />
      ) : null}
      {loading && !data ? <Loading /> : null}
      {error ? <ErrorState message={error} onRetry={reload} /> : null}
      {data && data.length === 0 && !adding ? <EmptyState>{t.events.empty}</EmptyState> : null}
      {data && data.length > 0 ? (
        <ul className="divide-y divide-stone-100">
          {data.map((event) => (
            <EventItem key={event.id} event={event} today={today ?? ""} onChanged={reload} />
          ))}
        </ul>
      ) : null}
    </Card>
  );
}
