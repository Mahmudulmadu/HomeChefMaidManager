"use client";

import { useState, useSyncExternalStore, type FormEvent } from "react";
import { RotateCcw, Save } from "lucide-react";
import * as api from "@/lib/api";
import type { Household } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { formatLongDay } from "@/lib/dates";
import { t } from "@/lib/strings";
import { Button, Card, ErrorState, Field, Loading, PageTitle, Pill, SectionTitle, inputClass } from "@/components/ui";
import { MemoryCard } from "@/components/MemoryCard";
import { AgentTeamCard } from "@/components/AgentTeamCard";

const CURRENCIES = ["USD", "EUR", "GBP", "AED", "SGD", "INR", "BDT", "AUD", "CAD", "JPY"];
const TIMEZONES = [
  "UTC",
  "Asia/Dubai",
  "Asia/Singapore",
  "Asia/Dhaka",
  "Asia/Kolkata",
  "Asia/Manila",
  "Asia/Jakarta",
  "Asia/Tokyo",
  "Asia/Hong_Kong",
  "Europe/London",
  "Europe/Paris",
  "America/New_York",
  "America/Toronto",
  "America/Los_Angeles",
  "Australia/Sydney",
];
const CHAT_KEY = "homechef.chat.conversation_id";

function HouseholdForm({ household, onSaved }: { household: Household; onSaved: (h: Household) => void }) {
  const [currency, setCurrency] = useState(household.currency);
  const [timezone, setTimezone] = useState(household.timezone);
  const [city, setCity] = useState(household.city);
  const [notes, setNotes] = useState(household.house_notes);
  const [emergency, setEmergency] = useState(household.emergency_number);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const saved = await api.updateHousehold({
        currency,
        timezone: timezone.trim(),
        city: city.trim(),
        house_notes: notes,
        emergency_number: emergency.trim(),
      });
      onSaved(saved);
      setMessage({ ok: true, text: t.common.saved });
    } catch (err) {
      setMessage({ ok: false, text: api.errorText(err) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t.settings.currency} htmlFor="set-currency">
          <select id="set-currency" className={inputClass} value={currency} onChange={(e) => setCurrency(e.target.value)}>
            {(CURRENCIES.includes(currency) ? CURRENCIES : [currency, ...CURRENCIES]).map((c) => (
              <option key={c}>{c}</option>
            ))}
          </select>
        </Field>
        <Field label={t.settings.timezone} htmlFor="set-tz" help={t.settings.timezoneHelp}>
          <input id="set-tz" list="tz-list" className={inputClass} value={timezone} onChange={(e) => setTimezone(e.target.value)} required />
          <datalist id="tz-list">
            {TIMEZONES.map((z) => (
              <option key={z} value={z} />
            ))}
          </datalist>
        </Field>
        <Field label={t.settings.city} htmlFor="set-city">
          <input id="set-city" className={inputClass} value={city} onChange={(e) => setCity(e.target.value)} />
        </Field>
        <Field label={t.settings.emergency} htmlFor="set-emergency">
          <input id="set-emergency" type="tel" className={inputClass} value={emergency} onChange={(e) => setEmergency(e.target.value)} />
        </Field>
      </div>
      <Field label={t.settings.houseNotes} htmlFor="set-notes" help={t.settings.houseNotesHelp}>
        <textarea id="set-notes" rows={5} className={inputClass} value={notes} onChange={(e) => setNotes(e.target.value)} />
      </Field>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" busy={busy} disabled={busy}>
          {busy ? null : <Save className="h-4 w-4" aria-hidden />}
          {busy ? t.common.saving : t.common.save}
        </Button>
        <p aria-live="polite" role={message && !message.ok ? "alert" : undefined} className={message?.ok ? "text-emerald-800" : "text-red-700"}>
          {message?.text}
        </p>
      </div>
    </form>
  );
}

function Members({ household }: { household: Household }) {
  return (
    <ul className="divide-y divide-stone-100">
      {household.members.map((m) => (
        <li key={m.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
          <span>
            <span className="font-medium text-stone-900">{m.name}</span>
            <span className="ml-2 text-sm capitalize text-stone-500">{m.role}</span>
          </span>
          <span className="flex flex-wrap gap-1.5">
            {m.allergies.length > 0 ? (
              m.allergies.map((a) => (
                <Pill key={a} tone="bad">
                  {t.settings.allergies}: {a.replace("_", " ")}
                </Pill>
              ))
            ) : (
              <Pill>
                {t.settings.allergies}: {t.settings.none}
              </Pill>
            )}
            {m.dislikes.length > 0 ? (
              <Pill>
                {t.settings.dislikes}: {m.dislikes.join(", ")}
              </Pill>
            ) : null}
          </span>
        </li>
      ))}
    </ul>
  );
}

function subscribePasscode(onChange: () => void) {
  window.addEventListener("storage", onChange);
  window.addEventListener(api.PASSCODE_CHANGED_EVENT, onChange);
  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(api.PASSCODE_CHANGED_EVENT, onChange);
  };
}

function PasscodeSection() {
  const stored = useSyncExternalStore(subscribePasscode, () => Boolean(api.getPasscode()), () => false);
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <p className="text-stone-700">{stored ? t.settings.passcodeStored : t.settings.passcodeNone}</p>
      {stored ? (
        <Button
          variant="secondary"
          size="sm"
          onClick={() => {
            api.setPasscode(null);
          }}
        >
          {t.settings.passcodeClear}
        </Button>
      ) : null}
    </div>
  );
}

function forgetChat() {
  try {
    window.localStorage.removeItem(CHAT_KEY);
  } catch {
    // ignore blocked storage
  }
}

/** The sample data's date, this visitor's AI use today, and Start over (for everyone, with a confirm). */
function DemoStatus({ onReset }: { onReset: () => void }) {
  const info = useApi(api.getDemoInfo);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  async function startOver() {
    if (!window.confirm(t.settings.startOverConfirm)) return;
    setBusy(true);
    setMessage(null);
    try {
      await api.startOver();
      forgetChat();
      setMessage({ ok: true, text: t.settings.startOverDone });
      info.reload();
      onReset();
      api.notifyDataChanged();
    } catch (err) {
      setMessage({ ok: false, text: api.errorText(err) });
    } finally {
      setBusy(false);
    }
  }

  if (info.loading && !info.data) return <Loading />;
  if (info.error) return <ErrorState message={info.error} onRetry={info.reload} />;
  if (!info.data) return null;
  const d = info.data;
  return (
    <div className="space-y-4">
      <p className="text-stone-700">
        {d.seeded_on ? t.settings.demoData(formatLongDay(d.seeded_on)) : null} {d.daily_reset ? t.settings.demoDaily(d.timezone) : null}
      </p>
      <div>
        <p className="text-sm text-stone-500">{t.settings.aiToday}</p>
        <p className="font-medium text-stone-900">{t.settings.aiTodayValue(d.allowance.requests, d.allowance.requests_limit)}</p>
        <p className="mt-1 text-sm text-stone-500">{t.settings.aiTodayHelp(d.allowance.resets)}</p>
      </div>
      {d.visitor_reset ? (
        <div className="space-y-2">
          <p className="text-sm text-stone-600">{t.settings.startOverHelp}</p>
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="secondary" busy={busy} disabled={busy} onClick={startOver}>
              {busy ? null : <RotateCcw className="h-4 w-4" aria-hidden />}
              {busy ? t.settings.startingOver : t.settings.startOver}
            </Button>
            <p aria-live="polite" role={message && !message.ok ? "alert" : undefined} className={message?.ok ? "text-emerald-800" : "text-red-700"}>
              {message?.text}
            </p>
          </div>
        </div>
      ) : null}
    </div>
  );
}

function DemoReset() {
  const [key, setKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      await api.resetDemo(key);
      forgetChat();
      setMessage({ ok: true, text: t.settings.resetDone });
    } catch (err) {
      setMessage({ ok: false, text: api.errorText(err) });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3">
      <p className="text-sm text-stone-600">{t.settings.demoHelp}</p>
      <Field label={t.settings.adminKey} htmlFor="admin-key">
        <input id="admin-key" type="password" autoComplete="off" className={inputClass} value={key} onChange={(e) => setKey(e.target.value)} required />
      </Field>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" variant="danger" busy={busy} disabled={busy || !key}>
          {busy ? null : <RotateCcw className="h-4 w-4" aria-hidden />}
          {busy ? t.settings.resetting : t.settings.reset}
        </Button>
        <p aria-live="polite" role={message && !message.ok ? "alert" : undefined} className={message?.ok ? "text-emerald-800" : "text-red-700"}>
          {message?.text}
        </p>
      </div>
    </form>
  );
}

export function SettingsView() {
  const household = useApi(api.getHousehold);
  const health = useApi(api.getHealth);
  return (
    <div className="space-y-5">
      <PageTitle>{t.settings.title}</PageTitle>

      <Card aria-labelledby="hh-title">
        <SectionTitle id="hh-title">{household.data?.name ?? t.settings.household}</SectionTitle>
        {household.loading && !household.data ? <Loading /> : null}
        {household.error ? <ErrorState message={household.error} onRetry={household.reload} /> : null}
        {household.data ? <HouseholdForm key={household.data.id} household={household.data} onSaved={household.setData} /> : null}
      </Card>

      {household.data ? (
        <Card aria-labelledby="members-title">
          <SectionTitle id="members-title">{t.settings.members}</SectionTitle>
          <Members household={household.data} />
        </Card>
      ) : null}

      <MemoryCard />

      <AgentTeamCard />

      <Card aria-labelledby="pass-title">
        <SectionTitle id="pass-title">{t.settings.passcode}</SectionTitle>
        <PasscodeSection />
      </Card>

      <Card aria-labelledby="demo-title">
        <SectionTitle id="demo-title">{t.settings.demo}</SectionTitle>
        <DemoStatus onReset={household.reload} />
        <details className="mt-5 border-t border-stone-100 pt-3">
          <summary className="cursor-pointer select-none text-sm font-medium text-stone-600">{t.settings.ownerReset}</summary>
          <div className="mt-3">
            <DemoReset />
          </div>
        </details>
      </Card>

      <Card aria-labelledby="about-title">
        <SectionTitle id="about-title">{t.settings.about}</SectionTitle>
        {health.loading && !health.data ? <Loading /> : null}
        {health.error ? <ErrorState message={health.error} onRetry={health.reload} /> : null}
        {health.data ? (
          <dl className="grid grid-cols-2 gap-2 text-sm">
            <dt className="text-stone-500">{t.settings.aiMode}</dt>
            <dd className="text-stone-900">{health.data.llm_mode === "fake" ? "Offline demo (scripted)" : "Azure OpenAI"}</dd>
            <dt className="text-stone-500">{t.settings.aiBudget}</dt>
            <dd className="text-stone-900">
              ${health.data.ai_spent_usd.toFixed(2)} of ${health.data.ai_budget_usd.toFixed(2)}
            </dd>
            <dt className="text-stone-500">{t.settings.database}</dt>
            <dd className="text-stone-900">{health.data.store === "cosmos" ? "Azure Cosmos DB" : "Local (SQLite)"}</dd>
            <dt className="text-stone-500">{t.settings.version}</dt>
            <dd className="text-stone-900">{health.data.version}</dd>
          </dl>
        ) : null}
        <p className="mt-3 text-sm text-stone-500">{t.settings.credit}</p>
      </Card>
    </div>
  );
}
