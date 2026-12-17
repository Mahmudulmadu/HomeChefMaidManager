"use client";

import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { AlertTriangle, ChefHat, ChevronDown, Clock, HeartHandshake, Home, Loader2, MessageCircleQuestion, Phone, Send } from "lucide-react";
import * as api from "@/lib/api";
import type { DayMeal, DaySheet, DaySheetTask } from "@/lib/types";
import { formatLongDay } from "@/lib/dates";
import { formatQty } from "@/lib/units";
import { t } from "@/lib/strings";
import { cx } from "@/components/ui";
import { SampleDataNote } from "@/components/AppShell";

// Task ticks live only in this browser and are never sent to the server.
function ticksKey(token: string, date: string) {
  return `sathi.ticks.${token}.${date}`;
}

/** A tick key per task kind: recurring tasks and event prep tasks have separate ids. */
function tickKey(task: DaySheetTask): string {
  return `${task.kind}-${task.id}`;
}

function readTicks(key: string): string[] {
  try {
    const raw = window.localStorage.getItem(key);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter((n): n is string => typeof n === "string") : [];
  } catch {
    return [];
  }
}

function writeTicks(key: string, ids: string[]) {
  try {
    window.localStorage.setItem(key, JSON.stringify(ids));
  } catch {
    // Storage blocked: ticks last for this visit only.
  }
}

function Section({ id, title, icon, children, className }: { id: string; title: string; icon: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section aria-labelledby={id} className={cx("rounded-2xl border border-stone-200 bg-white p-5", className)}>
      <h2 id={id} className="mb-3 flex items-center gap-2 text-xl font-semibold text-stone-900">
        {icon}
        {title}
      </h2>
      {children}
    </section>
  );
}

function Meal({ meal }: { meal: DayMeal }) {
  return (
    <li className="rounded-xl border border-stone-200 bg-stone-50">
      <details className="group">
        <summary className="flex cursor-pointer list-none items-start justify-between gap-3 p-4">
          <span>
            <span className="block text-base font-medium uppercase tracking-wide text-brand-700">
              {meal.event ? t.sathi.forEvent(meal.event) : (t.slots[meal.slot] ?? meal.slot)}
            </span>
            <span className="block text-xl font-semibold text-stone-900">{meal.recipe_name}</span>
            <span className="mt-1 flex items-center gap-1 text-stone-600">
              <Clock className="h-5 w-5" aria-hidden />
              {t.sathi.minutes(meal.minutes)} · {t.approval.servings(meal.servings)}
            </span>
          </span>
          <span className="mt-1 flex shrink-0 items-center gap-1 text-base font-medium text-brand-700">
            {t.sathi.showSteps}
            <ChevronDown className="h-5 w-5 transition-transform group-open:rotate-180" aria-hidden />
          </span>
        </summary>
        <div className="space-y-4 border-t border-stone-200 p-4">
          {meal.allergy_warnings.length > 0 ? (
            <ul className="space-y-1 rounded-xl border-2 border-red-500 bg-red-50 p-3 text-red-900">
              {meal.allergy_warnings.map((w, i) => (
                <li key={i} className="flex gap-2 font-medium">
                  <AlertTriangle className="mt-1 h-5 w-5 shrink-0" aria-hidden />
                  <span>
                    <span className="sr-only">Warning: </span>
                    {w}
                  </span>
                </li>
              ))}
            </ul>
          ) : null}
          <div>
            <h3 className="text-lg font-semibold text-stone-900">{t.sathi.ingredients}</h3>
            <ul className="mt-2 list-disc space-y-1 pl-6">
              {meal.ingredients.map((ing, i) => (
                <li key={i}>
                  {ing.staple ? ing.name : `${formatQty(ing.quantity, ing.unit)} ${ing.name}`}
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h3 className="text-lg font-semibold text-stone-900">{t.sathi.steps}</h3>
            <ol className="mt-2 list-decimal space-y-2 pl-6">
              {meal.steps.map((s, i) => (
                <li key={i}>{s}</li>
              ))}
            </ol>
          </div>
        </div>
      </details>
    </li>
  );
}

interface QA {
  q: string;
  a: string | null;
  error: string | null;
}

function AskSathi({ token }: { token: string }) {
  const [conversationId, setConversationId] = useState<number | null>(null);
  const [items, setItems] = useState<QA[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [items]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const q = input.trim();
    if (!q || sending) return;
    setSending(true);
    setInput("");
    setItems((list) => [...list, { q, a: null, error: null }]);
    try {
      const res = await api.askSathi(token, conversationId, q);
      setConversationId(res.conversation_id);
      setItems((list) => list.map((x, i) => (i === list.length - 1 ? { ...x, a: res.reply } : x)));
    } catch (err) {
      setItems((list) => list.map((x, i) => (i === list.length - 1 ? { ...x, error: api.errorText(err) } : x)));
      setInput(q);
    } finally {
      setSending(false);
    }
  }

  return (
    <Section id="ask-title" title={t.sathi.ask} icon={<MessageCircleQuestion className="h-6 w-6 text-brand-600" aria-hidden />}>
      <div aria-live="polite" className="space-y-4">
        {items.length === 0 ? <p className="text-stone-600">{t.sathi.askEmpty}</p> : null}
        {items.map((item, i) => (
          <div key={i} className="space-y-2">
            <p className="ml-auto w-fit max-w-[90%] rounded-2xl rounded-br-md bg-brand-600 px-4 py-2 text-white">
              <span className="sr-only">{t.sathi.you}: </span>
              {item.q}
            </p>
            {item.a ? (
              <p className="w-fit max-w-[90%] whitespace-pre-wrap rounded-2xl rounded-bl-md border border-stone-200 bg-stone-50 px-4 py-2 text-stone-900">
                <span className="sr-only">{t.sathi.title}: </span>
                {item.a}
              </p>
            ) : null}
            {!item.a && !item.error ? (
              <p role="status" className="flex items-center gap-2 text-stone-600">
                <Loader2 className="h-5 w-5 animate-spin" aria-hidden />
                {t.chat.thinking}
              </p>
            ) : null}
            {item.error ? (
              <p role="alert" className="rounded-xl bg-red-50 px-4 py-2 text-red-800">
                {item.error}
              </p>
            ) : null}
          </div>
        ))}
        <div ref={endRef} />
      </div>
      <form onSubmit={submit} className="mt-4 space-y-2">
        <label htmlFor="ask-input" className="block font-medium text-stone-800">
          {t.sathi.askLabel}
        </label>
        <div className="flex gap-2">
          <input
            id="ask-input"
            value={input}
            maxLength={500}
            onChange={(e) => setInput(e.target.value)}
            placeholder={t.sathi.askPlaceholder}
            className="min-h-14 flex-1 rounded-xl border border-stone-300 bg-white px-4 text-lg placeholder:text-stone-400"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="inline-flex min-h-14 items-center gap-2 rounded-xl bg-brand-600 px-5 text-lg font-semibold text-white hover:bg-brand-700 disabled:bg-brand-300"
          >
            {sending ? <Loader2 className="h-5 w-5 animate-spin" aria-hidden /> : <Send className="h-5 w-5" aria-hidden />}
            {t.sathi.askSend}
          </button>
        </div>
      </form>
    </Section>
  );
}

function Sheet({ token, sheet, ticks, onTick }: { token: string; sheet: DaySheet; ticks: string[]; onTick: (key: string) => void }) {
  const tel = sheet.emergency_number.replace(/[^\d+]/g, "");
  const done = sheet.tasks.filter((task) => ticks.includes(tickKey(task))).length;
  return (
    <div className="space-y-5">
      <header className="pt-2">
        <p className="flex items-center gap-2 text-lg font-medium text-brand-700">
          <ChefHat className="h-6 w-6" aria-hidden />
          {t.sathi.title} · {sheet.household_name}
        </p>
        <h1 className="mt-1 text-3xl font-semibold text-stone-900">{sheet.greeting}</h1>
        <p className="mt-1 text-stone-600">{formatLongDay(sheet.date)}</p>
      </header>

      <section aria-labelledby="allergy-title" className="rounded-2xl border-2 border-red-600 bg-red-50 p-5 text-red-950">
        <h2 id="allergy-title" className="mb-3 flex items-center gap-2 text-xl font-bold text-red-800">
          <AlertTriangle className="h-7 w-7" aria-hidden />
          {t.sathi.allergies}
        </h2>
        {sheet.allergy_alerts.length === 0 ? (
          <p>{t.sathi.noAllergies}</p>
        ) : (
          <ul className="space-y-2">
            {sheet.allergy_alerts.map((a, i) => (
              <li key={i} className="font-semibold">
                {a}
              </li>
            ))}
          </ul>
        )}
      </section>

      <Section id="tasks-title" title={t.sathi.tasks} icon={<Clock className="h-6 w-6 text-brand-600" aria-hidden />}>
        {sheet.tasks.length === 0 ? (
          <p className="text-stone-600">{t.sathi.tasksEmpty}</p>
        ) : (
          <>
            <p className="mb-3 text-base text-stone-500">
              {done} / {sheet.tasks.length} · {t.sathi.tasksPrivate}
            </p>
            <ul className="space-y-2">
              {sheet.tasks.map((task) => {
                const key = tickKey(task);
                const checked = ticks.includes(key);
                const inputId = `task-${key}`;
                return (
                  <li key={key}>
                    <label
                      htmlFor={inputId}
                      className={cx(
                        "flex cursor-pointer items-start gap-4 rounded-xl border p-4",
                        checked ? "border-emerald-200 bg-emerald-50" : "border-stone-200 bg-white",
                      )}
                    >
                      <input
                        id={inputId}
                        type="checkbox"
                        checked={checked}
                        onChange={() => onTick(key)}
                        className="mt-1 h-7 w-7 shrink-0 accent-brand-600"
                      />
                      <span className="flex-1">
                        <span className="block font-mono text-base font-semibold text-brand-800">{task.time}</span>
                        <span className={cx("block text-xl font-medium", checked ? "text-stone-500 line-through" : "text-stone-900")}>
                          {task.title}
                        </span>
                        {task.notes ? <span className="mt-1 block text-stone-600">{task.notes}</span> : null}
                        {checked ? <span className="mt-1 block text-base font-medium text-emerald-800">Done</span> : null}
                      </span>
                    </label>
                  </li>
                );
              })}
            </ul>
          </>
        )}
      </Section>

      <Section id="meals-title" title={t.sathi.meals} icon={<ChefHat className="h-6 w-6 text-brand-600" aria-hidden />}>
        {sheet.meals.length === 0 ? (
          <p className="text-stone-600">{t.sathi.mealsEmpty}</p>
        ) : (
          <ul className="space-y-3">
            {sheet.meals.map((m, i) => (
              <Meal key={`${m.slot}-${i}`} meal={m} />
            ))}
          </ul>
        )}
      </Section>

      {sheet.house_notes.length > 0 ? (
        <Section id="notes-title" title={t.sathi.houseNotes} icon={<Home className="h-6 w-6 text-brand-600" aria-hidden />}>
          <ul className="list-disc space-y-2 pl-6">
            {sheet.house_notes.map((n, i) => (
              <li key={i}>{n}</li>
            ))}
          </ul>
        </Section>
      ) : null}

      <Section id="rights-title" title={t.sathi.rights} icon={<HeartHandshake className="h-6 w-6 text-brand-600" aria-hidden />}>
        <ul className="list-disc space-y-2 pl-6">
          {sheet.rights_and_help.map((r, i) => (
            <li key={i}>{r}</li>
          ))}
        </ul>
        {tel ? (
          <a
            href={`tel:${tel}`}
            className="mt-4 inline-flex min-h-14 items-center gap-2 rounded-xl border-2 border-red-600 px-5 text-lg font-semibold text-red-700 hover:bg-red-50"
          >
            <Phone className="h-5 w-5" aria-hidden />
            {t.sathi.call} {sheet.emergency_number}
          </a>
        ) : null}
      </Section>

      <AskSathi token={token} />
    </div>
  );
}

type Load =
  | { state: "loading" }
  | { state: "error"; message: string; notFound: boolean }
  | { state: "ready"; sheet: DaySheet; ticks: string[] };

function SathiLoader({ token }: { token: string }) {
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    api.getDaySheet(token).then(
      (sheet) => {
        if (active) setLoad({ state: "ready", sheet, ticks: readTicks(ticksKey(token, sheet.date)) });
      },
      (err: unknown) => {
        if (active)
          setLoad({
            state: "error",
            message: api.errorText(err),
            notFound: err instanceof api.ApiError && err.status === 404,
          });
      },
    );
    return () => {
      active = false;
    };
  }, [token, attempt]);

  if (load.state === "loading")
    return (
      <p role="status" className="flex items-center gap-2 py-10 text-stone-600">
        <Loader2 className="h-6 w-6 animate-spin" aria-hidden />
        Loading your Day Sheet…
      </p>
    );

  if (load.state === "error")
    return (
      <div role="alert" className="mt-6 space-y-4 rounded-2xl border-2 border-red-300 bg-red-50 p-5 text-red-900">
        <p>{load.notFound ? t.sathi.notFound : load.message}</p>
        {!load.notFound ? (
          <button
            type="button"
            onClick={() => {
              setLoad({ state: "loading" });
              setAttempt((n) => n + 1);
            }}
            className="min-h-12 rounded-xl border border-red-300 bg-white px-5 font-semibold"
          >
            {t.common.retry}
          </button>
        ) : null}
      </div>
    );

  const { sheet, ticks } = load;
  function toggle(id: string) {
    const next = ticks.includes(id) ? ticks.filter((x) => x !== id) : [...ticks, id];
    writeTicks(ticksKey(token, sheet.date), next);
    setLoad({ state: "ready", sheet, ticks: next });
  }
  return <Sheet token={token} sheet={sheet} ticks={ticks} onTick={toggle} />;
}

/** The worker's Day Sheet. No account, no employer nav, no reporting back. */
export function SathiView() {
  const params = useSearchParams();
  const token = params.get("t")?.trim() ?? "";
  return (
    <div className="min-h-dvh bg-[#faf7f2] text-lg leading-relaxed text-stone-800">
      <main className="mx-auto max-w-2xl px-4 pb-16 pt-4">
        <SampleDataNote />
        {token ? (
          <SathiLoader key={token} token={token} />
        ) : (
          <div role="alert" className="mt-10 rounded-2xl border-2 border-amber-300 bg-amber-50 p-5 text-amber-950">
            <h1 className="mb-2 text-2xl font-semibold">{t.sathi.title}</h1>
            <p>{t.sathi.missingToken}</p>
          </div>
        )}
      </main>
    </div>
  );
}
