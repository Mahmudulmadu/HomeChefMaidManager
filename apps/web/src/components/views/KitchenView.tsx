"use client";

import Link from "next/link";
import { useId, useState, type FormEvent, type KeyboardEvent } from "react";
import { Check, Plus, Trash2, Wallet } from "lucide-react";
import * as api from "@/lib/api";
import type { GroceryItem, InventoryItem } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { formatMoney, toMajorText, toMinor } from "@/lib/money";
import { formatQty } from "@/lib/units";
import { formatDay } from "@/lib/dates";
import { t } from "@/lib/strings";
import { MealList } from "@/components/ApprovalCard";
import { ExpiryBadge } from "@/components/ExpiryBadge";
import { Button, Card, EmptyState, ErrorState, Field, Loading, PageTitle, Pill, cx, inputClass } from "@/components/ui";

type Tab = "inventory" | "plan" | "grocery";
const TABS: Tab[] = ["inventory", "plan", "grocery"];
const UNITS = ["g", "ml", "pcs"];
const LOCATIONS: InventoryItem["location"][] = ["fridge", "freezer", "pantry"];

function InventoryRow({ item, onSaved, onDeleted }: { item: InventoryItem; onSaved: (i: InventoryItem) => void; onDeleted: (id: number) => void }) {
  const [qty, setQty] = useState(String(item.quantity));
  const [busy, setBusy] = useState<"save" | "delete" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const id = useId();
  const changed = qty.trim() !== "" && Number(qty) !== item.quantity;

  async function save(e: FormEvent) {
    e.preventDefault();
    const value = Number(qty);
    if (!Number.isFinite(value) || value < 0) {
      setError("Enter a quantity of 0 or more.");
      return;
    }
    setBusy("save");
    setError(null);
    try {
      onSaved(await api.updateInventoryItem(item.id, { quantity: value }));
    } catch (err) {
      setError(api.errorText(err));
    } finally {
      setBusy(null);
    }
  }

  async function remove() {
    if (!window.confirm(t.kitchen.confirmDelete(item.name))) return;
    setBusy("delete");
    setError(null);
    try {
      await api.deleteInventoryItem(item.id);
      onDeleted(item.id);
    } catch (err) {
      setError(api.errorText(err));
      setBusy(null);
    }
  }

  return (
    <li className="py-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="font-medium capitalize text-stone-900">{item.name}</p>
          <p className="text-sm text-stone-500">
            {t.kitchen.locations[item.location] ?? item.location}
            {item.category ? ` · ${item.category}` : ""}
            {item.expiry_date ? ` · ${formatDay(item.expiry_date)}` : ""}
          </p>
        </div>
        <ExpiryBadge daysLeft={item.days_left} />
      </div>
      <form onSubmit={save} className="mt-2 flex items-center gap-2">
        <label htmlFor={id} className="sr-only">
          {t.kitchen.editQty(item.name)}
        </label>
        <input
          id={id}
          type="number"
          inputMode="decimal"
          min={0}
          step="any"
          value={qty}
          onChange={(e) => setQty(e.target.value)}
          className="w-24 rounded-lg border border-stone-300 px-2 py-1.5 text-right tabular-nums"
        />
        <span className="text-sm text-stone-600">{item.unit}</span>
        {changed ? (
          <Button type="submit" size="sm" busy={busy === "save"} disabled={busy !== null}>
            {busy === "save" ? null : <Check className="h-4 w-4" aria-hidden />}
            {t.common.save}
          </Button>
        ) : null}
        <Button
          variant="ghost"
          size="sm"
          className="ml-auto text-red-700 hover:bg-red-50"
          onClick={remove}
          disabled={busy !== null}
          busy={busy === "delete"}
          aria-label={`${t.common.delete} ${item.name}`}
        >
          {busy === "delete" ? null : <Trash2 className="h-4 w-4" aria-hidden />}
          <span className="hidden sm:inline">{t.common.delete}</span>
        </Button>
      </form>
      {error ? (
        <p role="alert" className="mt-1 text-sm text-red-700">
          {error}
        </p>
      ) : null}
    </li>
  );
}

function AddItemForm({ onAdded }: { onAdded: (i: InventoryItem) => void }) {
  const [name, setName] = useState("");
  const [quantity, setQuantity] = useState("");
  const [unit, setUnit] = useState("pcs");
  const [category, setCategory] = useState("");
  const [location, setLocation] = useState<InventoryItem["location"]>("fridge");
  const [expiry, setExpiry] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    const q = Number(quantity);
    if (!name.trim() || !Number.isFinite(q) || q <= 0) {
      setError("Enter a name and a quantity above 0.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const item = await api.createInventoryItem({
        name: name.trim().toLowerCase(),
        quantity: q,
        unit,
        category: category.trim() || undefined,
        location,
        expiry_date: expiry || null,
      });
      onAdded(item);
      setName("");
      setQuantity("");
      setCategory("");
      setExpiry("");
    } catch (err) {
      setError(api.errorText(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} aria-labelledby="add-title" className="space-y-3 rounded-xl bg-stone-50 p-4">
      <h3 id="add-title" className="font-semibold text-stone-900">
        {t.kitchen.addTitle}
      </h3>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <div className="col-span-2 sm:col-span-1">
          <Field label={t.kitchen.name} htmlFor="add-name">
            <input id="add-name" className={inputClass} value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. tomato" required />
          </Field>
        </div>
        <Field label={t.kitchen.quantity} htmlFor="add-qty">
          <input
            id="add-qty"
            type="number"
            inputMode="decimal"
            min={0}
            step="any"
            className={inputClass}
            value={quantity}
            onChange={(e) => setQuantity(e.target.value)}
            required
          />
        </Field>
        <Field label={t.kitchen.unit} htmlFor="add-unit">
          <select id="add-unit" className={inputClass} value={unit} onChange={(e) => setUnit(e.target.value)}>
            {UNITS.map((u) => (
              <option key={u}>{u}</option>
            ))}
          </select>
        </Field>
        <Field label={t.kitchen.location} htmlFor="add-loc">
          <select id="add-loc" className={inputClass} value={location} onChange={(e) => setLocation(e.target.value as InventoryItem["location"])}>
            {LOCATIONS.map((l) => (
              <option key={l} value={l}>
                {t.kitchen.locations[l]}
              </option>
            ))}
          </select>
        </Field>
        <Field label={`${t.kitchen.category} (${t.common.optional})`} htmlFor="add-cat">
          <input id="add-cat" className={inputClass} value={category} onChange={(e) => setCategory(e.target.value)} placeholder="e.g. vegetable" />
        </Field>
        <Field label={`${t.kitchen.expiry} (${t.common.optional})`} htmlFor="add-exp">
          <input id="add-exp" type="date" className={inputClass} value={expiry} onChange={(e) => setExpiry(e.target.value)} />
        </Field>
      </div>
      {error ? (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      ) : null}
      <Button type="submit" busy={busy} disabled={busy}>
        {busy ? null : <Plus className="h-4 w-4" aria-hidden />}
        {busy ? t.kitchen.adding : t.kitchen.add}
      </Button>
    </form>
  );
}

function sortInventory(items: InventoryItem[]): InventoryItem[] {
  return [...items].sort((a, b) => {
    if (a.expiry_date === b.expiry_date) return a.name.localeCompare(b.name);
    if (a.expiry_date === null) return 1;
    if (b.expiry_date === null) return -1;
    return a.expiry_date.localeCompare(b.expiry_date);
  });
}

function InventoryTab() {
  const { data, error, loading, reload, setData } = useApi(api.listInventory);
  return (
    <div className="space-y-5">
      {loading && !data ? <Loading /> : null}
      {error ? <ErrorState message={error} onRetry={reload} /> : null}
      {data && data.length === 0 ? <EmptyState>{t.kitchen.inventoryEmpty}</EmptyState> : null}
      {data && data.length > 0 ? (
        <ul className="divide-y divide-stone-100">
          {data.map((item) => (
            <InventoryRow
              key={`${item.id}-${item.quantity}`}
              item={item}
              onSaved={(i) => setData((prev) => (prev ?? []).map((x) => (x.id === i.id ? i : x)))}
              onDeleted={(id) => setData((prev) => (prev ?? []).filter((x) => x.id !== id))}
            />
          ))}
        </ul>
      ) : null}
      {data || error ? <AddItemForm onAdded={(i) => setData((prev) => sortInventory([...(prev ?? []), i]))} /> : null}
    </div>
  );
}

function PlanTab() {
  const { data, error, loading, reload } = useApi(api.getCurrentMealPlan);
  if (loading) return <Loading />;
  if (error) return <ErrorState message={error} onRetry={reload} />;
  if (!data || data.meals.length === 0)
    return (
      <EmptyState action={<Link prefetch={false} href="/chat/" className="font-medium text-brand-700 underline underline-offset-4">{t.home.planInChat}</Link>}>
        {t.kitchen.planEmpty}
      </EmptyState>
    );
  return (
    <div className="space-y-3">
      <p className="text-sm text-stone-600">
        {formatDay(data.from_date)} – {formatDay(data.to_date)}
      </p>
      <MealList meals={data.meals} />
    </div>
  );
}

function GroceryRow({ item, currency, onChange }: { item: GroceryItem; currency: string; onChange: (i: GroceryItem) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const id = useId();

  async function toggle() {
    setBusy(true);
    setError(null);
    try {
      onChange(await api.setGroceryItemChecked(item.id, !item.checked));
    } catch (err) {
      setError(api.errorText(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="py-2.5">
      <div className="flex items-center gap-3">
        <input
          id={id}
          type="checkbox"
          checked={item.checked}
          disabled={busy}
          onChange={toggle}
          className="h-5 w-5 shrink-0 rounded accent-brand-600"
        />
        <label htmlFor={id} className={cx("flex-1 cursor-pointer", item.checked && "text-stone-400 line-through")}>
          <span className="capitalize">{item.name}</span>{" "}
          <span className="text-sm text-stone-500 tabular-nums">
            {formatQty(item.quantity, item.unit)}
          </span>
          {item.checked ? <span className="sr-only"> (bought)</span> : null}
        </label>
        {item.source !== "plan" ? <Pill>{t.kitchen.sources[item.source] ?? item.source}</Pill> : null}
        <span className="tabular-nums text-stone-700">{formatMoney(item.est_price_minor, currency)}</span>
      </div>
      {error ? (
        <p role="alert" className="mt-1 text-sm text-red-700">
          {error}
        </p>
      ) : null}
    </li>
  );
}

/** Record what the bought items cost (prefilled with their estimate) as grocery spending. */
function BoughtToBudget({ items, currency }: { items: GroceryItem[]; currency: string }) {
  const id = useId();
  const bought = items.filter((i) => i.checked).reduce((sum, i) => sum + i.est_price_minor, 0);
  const [open, setOpen] = useState(false);
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  async function save(e: FormEvent) {
    e.preventDefault();
    const minor = toMinor(amount, currency);
    if (minor === null || minor <= 0) {
      setError(t.budget.amountInvalid);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const added = await api.createExpense({ date: null, amount_minor: minor, category: "groceries", description: t.kitchen.toBudgetDescription });
      setDone(t.kitchen.toBudgetDone(formatMoney(added.amount_minor, currency)));
      setOpen(false);
      api.notifyDataChanged();
    } catch (err) {
      setError(api.errorText(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="rounded-xl border border-stone-200 p-3">
      {done ? (
        <p role="status" className="mb-2 text-sm text-emerald-800">
          {done}{" "}
          <Link prefetch={false} href="/budget/" className="font-medium underline underline-offset-4">
            {t.kitchen.openBudget}
          </Link>
        </p>
      ) : null}
      {open ? (
        <form onSubmit={save} className="space-y-3">
          <p className="text-sm text-stone-600">{t.kitchen.toBudgetHelp}</p>
          <Field label={`${t.kitchen.toBudgetAmount} (${currency})`} htmlFor={`${id}-amount`}>
            <input id={`${id}-amount`} className={inputClass} inputMode="decimal" autoComplete="off" required value={amount} onChange={(e) => setAmount(e.target.value)} />
          </Field>
          {error ? (
            <p role="alert" className="text-sm text-red-700">
              {error}
            </p>
          ) : null}
          <div className="flex flex-wrap gap-2">
            <Button type="submit" size="sm" busy={busy} disabled={busy}>
              {t.kitchen.toBudgetSave}
            </Button>
            <Button variant="secondary" size="sm" onClick={() => setOpen(false)} disabled={busy}>
              {t.common.cancel}
            </Button>
          </div>
        </form>
      ) : (
        <>
          <Button
            variant="secondary"
            size="sm"
            disabled={bought === 0}
            onClick={() => {
              setAmount(toMajorText(bought, currency));
              setError(null);
              setDone(null);
              setOpen(true);
            }}
          >
            <Wallet className="h-4 w-4" aria-hidden />
            {t.kitchen.toBudget}
          </Button>
          {bought === 0 ? <p className="mt-1 text-xs text-stone-500">{t.kitchen.toBudgetNone}</p> : null}
        </>
      )}
    </div>
  );
}

function GroceryTab() {
  const { data, error, loading, reload, setData } = useApi(api.getCurrentGroceryList);
  if (loading && !data) return <Loading />;
  if (error && !data) return <ErrorState message={error} onRetry={reload} />;
  if (!data || data.items.length === 0)
    return <EmptyState>{t.kitchen.groceryEmpty}</EmptyState>;
  const remaining = data.items.filter((i) => !i.checked).reduce((sum, i) => sum + i.est_price_minor, 0);
  return (
    <div className="space-y-4">
      <ul className="divide-y divide-stone-100">
        {data.items.map((item) => (
          <GroceryRow
            key={item.id}
            item={item}
            currency={data.currency}
            onChange={(i) => setData((prev) => (prev ? { ...prev, items: prev.items.map((x) => (x.id === i.id ? i : x)) } : null))}
          />
        ))}
      </ul>
      <dl className="space-y-1 rounded-xl bg-stone-50 p-3">
        <div className="flex justify-between">
          <dt className="text-stone-600">{t.kitchen.remaining}</dt>
          <dd className="tabular-nums text-stone-800">{formatMoney(remaining, data.currency)}</dd>
        </div>
        <div className="flex justify-between font-semibold">
          <dt className="text-stone-900">{t.kitchen.total}</dt>
          <dd className="tabular-nums text-stone-900">{formatMoney(data.total_minor, data.currency)}</dd>
        </div>
      </dl>
      <BoughtToBudget items={data.items} currency={data.currency} />
    </div>
  );
}

export function KitchenView() {
  const [tab, setTab] = useState<Tab>("inventory");

  function onKey(e: KeyboardEvent<HTMLDivElement>) {
    const i = TABS.indexOf(tab);
    let next: Tab | null = null;
    if (e.key === "ArrowRight") next = TABS[(i + 1) % TABS.length];
    if (e.key === "ArrowLeft") next = TABS[(i + TABS.length - 1) % TABS.length];
    if (next) {
      e.preventDefault();
      setTab(next);
      document.getElementById(`tab-${next}`)?.focus();
    }
  }

  return (
    <div>
      <PageTitle>{t.kitchen.title}</PageTitle>
      <div role="tablist" aria-label={t.kitchen.title} onKeyDown={onKey} className="mb-4 grid grid-cols-3 gap-1 rounded-2xl bg-stone-200/70 p-1">
        {TABS.map((id) => (
          <button
            key={id}
            id={`tab-${id}`}
            type="button"
            role="tab"
            aria-selected={tab === id}
            aria-controls={`panel-${id}`}
            tabIndex={tab === id ? 0 : -1}
            onClick={() => setTab(id)}
            className={cx(
              "min-h-10 rounded-xl px-2 text-sm font-medium",
              tab === id ? "bg-white text-brand-800 shadow-sm" : "text-stone-600 hover:text-stone-900",
            )}
          >
            {t.kitchen.tabs[id]}
          </button>
        ))}
      </div>
      <Card as="div">
        <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
          {tab === "inventory" ? <InventoryTab /> : null}
          {tab === "plan" ? <PlanTab /> : null}
          {tab === "grocery" ? <GroceryTab /> : null}
        </div>
      </Card>
    </div>
  );
}
