"use client";

import { useCallback, useId, useState, type FormEvent } from "react";
import { ChevronLeft, ChevronRight, Lightbulb, Lock, Pencil, Plus, Trash2 } from "lucide-react";
import * as api from "@/lib/api";
import type { BudgetCategory, BudgetStatus, BudgetSummary, CategoryOption, Expense, ExpenseCreate } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { formatMoney, toMajorText, toMinor } from "@/lib/money";
import { addDays, addMonths, formatDay, lastDayOfMonth, monthLabel } from "@/lib/dates";
import { t } from "@/lib/strings";
import { LevelIcon, Meter, StatusLabel } from "@/components/BudgetMeter";
import { BudgetTrend } from "@/components/BudgetTrend";
import { Button, Card, EmptyState, ErrorState, Field, Loading, PageTitle, Pill, SectionTitle, cx, inputClass } from "@/components/ui";

const MAX_DAYS_BACK = 400; // the server's limit for back-dated spending
const FIRST_ROWS = 8;
const STATUS_ORDER: Record<BudgetStatus, number> = { over: 0, pace: 1, near: 2, ok: 3, no_limit: 4 };

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-xl bg-stone-50 p-3">
      <dt className="text-xs text-stone-500">{label}</dt>
      <dd className="mt-0.5 font-semibold text-stone-900">{value}</dd>
    </div>
  );
}

function meterLabel(name: string, spent: string, limit: string | null, projected: string | null, status: BudgetStatus): string {
  return [
    `${name}: ${spent} ${t.budget.spent.toLowerCase()}`,
    limit ? t.budget.ofBudget(limit) : t.budget.noBudget,
    projected ? t.budget.projectedNote(projected) : null,
    t.budget.status[status],
  ]
    .filter(Boolean)
    .join(", ");
}

function Overview({ s }: { s: BudgetSummary }) {
  const money = (v: number) => formatMoney(v, s.currency);
  const limit = s.total_limit_minor;
  const projected = s.current ? s.projected_total_minor : null;
  return (
    <Card aria-labelledby="overview-title">
      <h2 id="overview-title" className="text-sm font-medium text-stone-600">
        {t.budget.spentIn(s.label)}
      </h2>
      <p className="mt-1 text-5xl font-semibold tracking-tight text-stone-900">{money(s.total_spent_minor)}</p>
      <p className="mt-2 text-stone-600">
        {limit ? t.budget.ofBudget(money(limit)) : t.budget.noBudget} ·{" "}
        {s.current ? t.budget.dayOf(s.days_elapsed, s.days_in_month) : t.budget.fullMonth}
      </p>
      <div className="mt-4">
        <Meter
          size="lg"
          spent={s.total_spent_minor}
          limit={limit}
          projected={projected}
          status={s.total_status}
          label={meterLabel(s.label, money(s.total_spent_minor), limit ? money(limit) : null, projected !== null ? money(projected) : null, s.total_status)}
        />
      </div>
      <StatusLabel status={s.total_status} className="mt-2" />
      <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
        {projected !== null ? <Stat label={t.budget.onPace} value={money(projected)} /> : null}
        {limit ? (
          s.total_spent_minor <= limit ? (
            <Stat label={t.budget.left} value={money(limit - s.total_spent_minor)} />
          ) : (
            <Stat label={t.budget.overBy} value={money(s.total_spent_minor - limit)} />
          )
        ) : null}
        <Stat label={t.budget.monthTotal(monthLabel(addMonths(s.month, -1)))} value={money(s.previous_total_minor)} />
      </dl>
    </Card>
  );
}

function Watch({ s }: { s: BudgetSummary }) {
  return (
    <Card aria-labelledby="watch-title">
      <SectionTitle id="watch-title">{t.budget.watch}</SectionTitle>
      {s.insights.length === 0 ? (
        <EmptyState>{t.budget.watchEmpty}</EmptyState>
      ) : (
        <ul className="space-y-3">
          {s.insights.map((i, n) => (
            <li key={n} className="flex gap-2">
              <LevelIcon level={i.level} />
              <div>
                <p className="text-stone-800">{i.text}</p>
                {i.tip ? (
                  <p className="mt-1 flex items-start gap-1.5 text-sm text-stone-600">
                    <Lightbulb className="mt-0.5 h-4 w-4 shrink-0 text-stone-400" aria-hidden />
                    <span>
                      <span className="font-medium text-stone-700">{t.budget.savingIdea}:</span> {i.tip}
                    </span>
                  </p>
                ) : null}
              </div>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

function CategoryRow({ c, currency, current }: { c: BudgetCategory; currency: string; current: boolean }) {
  const money = (v: number) => formatMoney(v, currency);
  const projected = current ? c.projected_minor : null;
  const notes = [
    c.limit_minor ? t.budget.ofBudget(money(c.limit_minor)) : t.budget.noBudget,
    projected !== null ? t.budget.projectedNote(money(projected)) : c.average_minor !== null ? t.budget.averageNote(money(c.average_minor)) : null,
    c.unusual ? t.budget.upNote : null,
  ].filter(Boolean);
  return (
    <li className="py-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-medium text-stone-900">{c.label}</p>
          <StatusLabel status={c.status} className="text-xs" />
        </div>
        <p className="shrink-0 font-semibold tabular-nums text-stone-900">{money(c.spent_minor)}</p>
      </div>
      <div className="mt-2">
        <Meter
          spent={c.spent_minor}
          limit={c.limit_minor}
          projected={projected}
          status={c.status}
          label={meterLabel(c.label, money(c.spent_minor), c.limit_minor ? money(c.limit_minor) : null, projected !== null ? money(projected) : null, c.status)}
        />
      </div>
      <p className="mt-1.5 text-sm text-stone-600">{notes.join(" · ")}</p>
    </li>
  );
}

function Categories({ s }: { s: BudgetSummary }) {
  const rows = [...s.categories].sort((a, b) => STATUS_ORDER[a.status] - STATUS_ORDER[b.status] || b.spent_minor - a.spent_minor);
  return (
    <Card aria-labelledby="categories-title">
      <SectionTitle id="categories-title">{t.budget.categories}</SectionTitle>
      {rows.length === 0 ? (
        <EmptyState>{t.budget.categoriesEmpty}</EmptyState>
      ) : (
        <ul className="divide-y divide-stone-100">
          {rows.map((c) => (
            <CategoryRow key={c.category} c={c} currency={s.currency} current={s.current} />
          ))}
        </ul>
      )}
    </Card>
  );
}

interface FormValues {
  date: string;
  amount: string;
  category: string;
  description: string;
}

function ExpenseForm({
  initial,
  options,
  currency,
  today,
  submitLabel,
  onSubmit,
  onCancel,
}: {
  initial: FormValues;
  options: CategoryOption[];
  currency: string;
  today: string;
  submitLabel: string;
  onSubmit: (body: ExpenseCreate) => Promise<void>;
  onCancel: () => void;
}) {
  const id = useId();
  const [v, setV] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const minor = toMinor(v.amount, currency);
    if (minor === null || minor <= 0) {
      setError(t.budget.amountInvalid);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await onSubmit({ date: v.date, amount_minor: minor, category: v.category, description: v.description.trim() });
    } catch (err) {
      setError(api.errorText(err));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3 rounded-xl border border-stone-200 bg-stone-50 p-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label={`${t.budget.amount} (${currency})`} htmlFor={`${id}-amount`}>
          <input
            id={`${id}-amount`}
            className={inputClass}
            inputMode="decimal"
            autoComplete="off"
            required
            value={v.amount}
            onChange={(e) => setV({ ...v, amount: e.target.value })}
          />
        </Field>
        <Field label={t.budget.category} htmlFor={`${id}-category`}>
          <select id={`${id}-category`} className={inputClass} value={v.category} onChange={(e) => setV({ ...v, category: e.target.value })}>
            {options
              .filter((o) => o.key !== "staff" || v.category === "staff")
              .map((o) => (
                <option key={o.key} value={o.key}>
                  {o.label}
                </option>
              ))}
          </select>
        </Field>
        <Field label={t.budget.date} htmlFor={`${id}-date`}>
          <input
            id={`${id}-date`}
            type="date"
            className={inputClass}
            required
            min={addDays(today, -MAX_DAYS_BACK)}
            max={today}
            value={v.date}
            onChange={(e) => setV({ ...v, date: e.target.value })}
          />
        </Field>
        <Field label={`${t.budget.description} (${t.common.optional})`} htmlFor={`${id}-description`} help={t.budget.descriptionHelp}>
          <input
            id={`${id}-description`}
            className={inputClass}
            maxLength={80}
            value={v.description}
            onChange={(e) => setV({ ...v, description: e.target.value })}
          />
        </Field>
      </div>
      {error ? (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      ) : null}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" size="sm" busy={busy} disabled={busy}>
          {busy ? t.common.saving : submitLabel}
        </Button>
        <Button variant="secondary" size="sm" onClick={onCancel} disabled={busy}>
          {t.common.cancel}
        </Button>
      </div>
    </form>
  );
}

function ExpenseRow({
  e,
  currency,
  onEdit,
  onDelete,
}: {
  e: Expense;
  currency: string;
  onEdit: () => void;
  onDelete: () => void;
}) {
  return (
    <div className="flex items-start gap-3">
      <div className="min-w-0 flex-1">
        <p className="font-medium text-stone-900">{e.description}</p>
        <p className="text-sm text-stone-500">
          {formatDay(e.date)} · {e.category_label}
          {e.source !== "manual" ? (
            <span className="ml-2">
              <Pill tone={e.source === "pay_run" ? "neutral" : "brand"}>{t.budget.sources[e.source]}</Pill>
            </span>
          ) : null}
        </p>
      </div>
      <p className="shrink-0 pt-0.5 font-semibold tabular-nums text-stone-900">{formatMoney(e.amount_minor, currency)}</p>
      {e.locked ? (
        <span className="flex h-9 w-9 shrink-0 items-center justify-center">
          <Lock className="h-4 w-4 text-stone-400" aria-hidden />
          <span className="sr-only">{t.budget.locked}</span>
        </span>
      ) : (
        <div className="-mr-2 flex shrink-0">
          <Button variant="ghost" size="sm" aria-label={t.budget.edit(e.description)} onClick={onEdit}>
            <Pencil className="h-4 w-4" aria-hidden />
          </Button>
          <Button variant="ghost" size="sm" aria-label={t.budget.remove(e.description)} onClick={onDelete} className="text-red-700 hover:bg-red-50">
            <Trash2 className="h-4 w-4" aria-hidden />
          </Button>
        </div>
      )}
    </div>
  );
}

function Expenses({ s, today, onChanged }: { s: BudgetSummary; today: string; onChanged: () => void }) {
  const fetcher = useCallback(() => api.listExpenses(s.month), [s.month]);
  const list = useApi(fetcher);
  const [filter, setFilter] = useState("");
  const [showAll, setShowAll] = useState(false);
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const filterId = useId();

  const changed = () => {
    list.reload();
    onChanged();
  };

  async function remove(e: Expense) {
    if (!window.confirm(t.budget.confirmDelete(e.description))) return;
    setError(null);
    try {
      await api.deleteExpense(e.id);
      changed();
    } catch (err) {
      setError(api.errorText(err));
    }
  }

  const matching = (list.data ?? []).filter((e) => !filter || e.category === filter);
  const rows = showAll ? matching : matching.slice(0, FIRST_ROWS);
  const anyLocked = rows.some((e) => e.locked);
  const defaultDate = s.current ? today : lastDayOfMonth(s.month);

  return (
    <Card aria-labelledby="expenses-title">
      <SectionTitle
        id="expenses-title"
        action={
          !adding ? (
            <Button size="sm" className="shrink-0 whitespace-nowrap" onClick={() => { setAdding(true); setEditing(null); }}>
              <Plus className="h-4 w-4" aria-hidden />
              {t.budget.add}
            </Button>
          ) : null
        }
      >
        {t.budget.expenses(s.label)}
      </SectionTitle>
      {adding ? (
        <div className="mb-4">
          <ExpenseForm
            initial={{ date: defaultDate, amount: "", category: "groceries", description: "" }}
            options={s.category_options}
            currency={s.currency}
            today={today}
            submitLabel={t.budget.add}
            onCancel={() => setAdding(false)}
            onSubmit={async (body) => {
              await api.createExpense(body);
              setAdding(false);
              changed();
            }}
          />
        </div>
      ) : null}
      <div className="mb-2 flex items-center gap-2">
        <label htmlFor={filterId} className="text-sm text-stone-600">
          {t.budget.filter}
        </label>
        <select id={filterId} className="rounded-lg border border-stone-300 bg-white px-2 py-1 text-sm text-stone-800" value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="">{t.budget.allCategories}</option>
          {s.category_options.map((o) => (
            <option key={o.key} value={o.key}>
              {o.label}
            </option>
          ))}
        </select>
      </div>
      {error ? <ErrorState message={error} /> : null}
      {list.loading && !list.data ? <Loading /> : null}
      {list.error ? <ErrorState message={list.error} onRetry={list.reload} /> : null}
      {list.data && matching.length === 0 ? <EmptyState>{t.budget.expensesEmpty}</EmptyState> : null}
      {rows.length > 0 ? (
        <ul className="divide-y divide-stone-100">
          {rows.map((e) => (
            <li key={e.id} className="py-3">
              {editing === e.id ? (
                <ExpenseForm
                  initial={{ date: e.date, amount: toMajorText(e.amount_minor, s.currency), category: e.category, description: e.description }}
                  options={s.category_options}
                  currency={s.currency}
                  today={today}
                  submitLabel={t.common.save}
                  onCancel={() => setEditing(null)}
                  onSubmit={async (body) => {
                    await api.updateExpense(e.id, { ...body, date: body.date ?? undefined });
                    setEditing(null);
                    changed();
                  }}
                />
              ) : (
                <ExpenseRow e={e} currency={s.currency} onEdit={() => { setEditing(e.id); setAdding(false); }} onDelete={() => remove(e)} />
              )}
            </li>
          ))}
        </ul>
      ) : null}
      {matching.length > FIRST_ROWS ? (
        <Button variant="ghost" size="sm" className="mt-1" aria-expanded={showAll} onClick={() => setShowAll(!showAll)}>
          {showAll ? t.budget.showFewer : t.budget.showAll(matching.length)}
        </Button>
      ) : null}
      {anyLocked ? (
        <p className="mt-2 flex items-start gap-1.5 text-xs text-stone-500">
          <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
          {t.budget.locked}
        </p>
      ) : null}
    </Card>
  );
}

function LimitRow({ option, value, currency, onSaved }: { option: CategoryOption; value: number | null; currency: string; onSaved: () => void }) {
  const id = useId();
  const [text, setText] = useState(value ? toMajorText(value, currency) : "");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<{ ok: boolean; text: string } | null>(null);

  async function save(e: FormEvent) {
    e.preventDefault();
    const minor = text.trim() === "" ? null : toMinor(text, currency);
    if (minor !== null && minor < 0) {
      setNote({ ok: false, text: t.budget.amountInvalid });
      return;
    }
    if (text.trim() !== "" && minor === null) {
      setNote({ ok: false, text: t.budget.amountInvalid });
      return;
    }
    setBusy(true);
    setNote(null);
    try {
      await api.setBudgetLimit(option.key, minor || null);
      setNote({ ok: true, text: t.budget.limitSaved });
      onSaved();
    } catch (err) {
      setNote({ ok: false, text: api.errorText(err) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="py-2.5">
      <form onSubmit={save} className="flex flex-wrap items-center gap-2">
        <label htmlFor={id} className="min-w-40 flex-1 text-stone-800">
          {option.label}
          <span className="sr-only"> ({t.budget.limitFor(option.label)})</span>
        </label>
        <input
          id={id}
          className="w-28 rounded-lg border border-stone-300 bg-white px-2 py-1.5 text-right tabular-nums text-stone-900"
          inputMode="decimal"
          autoComplete="off"
          placeholder={t.common.notSet}
          value={text}
          onChange={(e) => setText(e.target.value)}
        />
        <Button type="submit" variant="secondary" size="sm" busy={busy} disabled={busy}>
          {t.common.save}
        </Button>
        {note ? (
          <p role={note.ok ? "status" : "alert"} className={cx("w-full text-sm", note.ok ? "text-emerald-800" : "text-red-700")}>
            {note.text}
          </p>
        ) : null}
      </form>
    </li>
  );
}

function Limits({ s, onChanged }: { s: BudgetSummary; onChanged: () => void }) {
  return (
    <Card aria-labelledby="limits-title">
      <details>
        <summary className="cursor-pointer">
          <h2 id="limits-title" className="inline text-lg font-semibold text-stone-900">
            {t.budget.limits}
          </h2>
          {s.total_limit_minor ? (
            <span className="ml-2 text-sm text-stone-500">{t.budget.totalBudget(formatMoney(s.total_limit_minor, s.currency))}</span>
          ) : null}
        </summary>
        <p className="mt-2 text-sm text-stone-600">{t.budget.limitsHelp}</p>
        <ul className="mt-2 divide-y divide-stone-100">
          {s.category_options.map((o) => (
            <LimitRow key={o.key} option={o} value={s.limits[o.key] ?? null} currency={s.currency} onSaved={onChanged} />
          ))}
        </ul>
      </details>
    </Card>
  );
}

function BudgetMonth({ month, today, canGoNext, onMove }: { month: string; today: string; canGoNext: boolean; onMove: (delta: number) => void }) {
  const fetcher = useCallback(() => api.getBudget(month), [month]);
  const summary = useApi(fetcher);
  const s = summary.data;
  const { reload } = summary;
  const changed = useCallback(() => {
    reload();
    api.notifyDataChanged();
  }, [reload]);

  return (
    <>
      <div className="flex items-center justify-between gap-2" role="group" aria-label={t.budget.month}>
        <Button variant="secondary" size="sm" onClick={() => onMove(-1)} aria-label={t.budget.prevMonth}>
          <ChevronLeft className="h-4 w-4" aria-hidden />
        </Button>
        <p className="font-medium text-stone-900" aria-live="polite">
          {monthLabel(month)}
        </p>
        <Button variant="secondary" size="sm" onClick={() => onMove(1)} aria-label={t.budget.nextMonth} disabled={!canGoNext}>
          <ChevronRight className="h-4 w-4" aria-hidden />
        </Button>
      </div>
      {summary.loading && !s ? <Loading /> : null}
      {summary.error ? <ErrorState message={summary.error} onRetry={summary.reload} /> : null}
      {s ? (
        <div className={cx("space-y-5", summary.loading && "opacity-70")}>
          <Overview s={s} />
          <Watch s={s} />
          <Categories s={s} />
          <Card aria-labelledby="trend-title">
            <SectionTitle id="trend-title">{t.budget.trend}</SectionTitle>
            <p className="mb-4 text-sm text-stone-600">{t.budget.trendHelp}</p>
            <BudgetTrend trend={s.trend} limit={s.total_limit_minor} currency={s.currency} current={s.current} />
          </Card>
          <Expenses s={s} today={today} onChanged={changed} />
          <Limits s={s} onChanged={changed} />
        </div>
      ) : null}
    </>
  );
}

export function BudgetView() {
  const household = useApi(api.getHousehold);
  const today = household.data?.today;
  const current = today?.slice(0, 7);
  const [picked, setPicked] = useState<string | null>(null);
  const month = picked ?? current;
  return (
    <div className="space-y-5">
      <PageTitle subtitle={t.budget.subtitle}>{t.budget.title}</PageTitle>
      {household.error ? <ErrorState message={household.error} onRetry={household.reload} /> : null}
      {household.loading && !household.data ? <Loading /> : null}
      {month && today && current ? (
        <BudgetMonth key={month} month={month} today={today} canGoNext={month < current} onMove={(d) => setPicked(addMonths(month, d))} />
      ) : null}
    </div>
  );
}
