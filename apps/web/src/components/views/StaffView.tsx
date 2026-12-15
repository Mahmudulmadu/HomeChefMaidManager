"use client";

import Link from "next/link";
import { useCallback, useState, type FormEvent } from "react";
import { ChevronLeft, ChevronRight, Copy, ExternalLink, Send, UserRound } from "lucide-react";
import * as api from "@/lib/api";
import type { ApprovalCard as CardData, AttendanceStatus, Household, Staff } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { formatMoney, toMinor } from "@/lib/money";
import { addMonths, formatDateTime, monthLabel } from "@/lib/dates";
import { t } from "@/lib/strings";
import { ApprovalCard } from "@/components/ApprovalCard";
import { AttendanceGrid } from "@/components/AttendanceGrid";
import { PayBreakdown } from "@/components/PayBreakdown";
import { Button, Card, EmptyState, ErrorState, Field, Loading, PageTitle, Pill, SectionTitle, cx, inputClass } from "@/components/ui";

function StaffCard({ staff }: { staff: Staff }) {
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState<string | null>(null);

  async function copy() {
    setCopyError(null);
    const url = new URL(staff.sathi_path, window.location.origin).toString();
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopyError(url);
    }
  }

  return (
    <Card aria-labelledby={`staff-${staff.id}`}>
      <div className="flex items-center gap-3">
        <span className="flex h-12 w-12 items-center justify-center rounded-full bg-brand-100 text-brand-800">
          <UserRound className="h-6 w-6" aria-hidden />
        </span>
        <div>
          <h2 id={`staff-${staff.id}`} className="text-lg font-semibold text-stone-900">
            {staff.name}
          </h2>
          <p className="text-sm capitalize text-stone-500">{staff.role}</p>
        </div>
        <span className="ml-auto">
          <Pill tone={staff.today_status === "absent" ? "bad" : "neutral"}>
            Today: {staff.today_status ? t.attendance[staff.today_status] : t.notRecorded}
          </Pill>
        </span>
      </div>
      <dl className="mt-4 grid grid-cols-2 gap-3">
        <div className="rounded-xl bg-stone-50 p-3">
          <dt className="text-xs text-stone-500">{t.staff.salary}</dt>
          <dd className="font-semibold tabular-nums text-stone-900">{formatMoney(staff.monthly_salary_minor, staff.currency)}</dd>
        </div>
        <div className="rounded-xl bg-stone-50 p-3">
          <dt className="text-xs text-stone-500">{t.staff.dayOff}</dt>
          <dd className="font-semibold text-stone-900">{t.weekdays[staff.weekly_day_off] ?? "—"}</dd>
        </div>
      </dl>
      <div className="mt-4 rounded-xl border border-brand-200 bg-brand-50/60 p-3">
        <p className="font-medium text-stone-900">{t.staff.sathiLink}</p>
        <p className="mt-1 text-sm text-stone-600">{t.staff.sathiHelp}</p>
        <p className="mt-2 break-all rounded-lg bg-white px-2 py-1 font-mono text-xs text-stone-700">{staff.sathi_path}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button variant="secondary" size="sm" onClick={copy}>
            <Copy className="h-4 w-4" aria-hidden />
            <span aria-live="polite">{copied ? t.staff.copied : t.staff.copy}</span>
          </Button>
          <Link prefetch={false}
            href={staff.sathi_path}
            target="_blank"
            rel="noopener"
            className="inline-flex min-h-9 items-center gap-2 rounded-xl px-3 text-sm font-medium text-brand-700 hover:bg-brand-50"
          >
            <ExternalLink className="h-4 w-4" aria-hidden />
            {t.staff.open}
          </Link>
        </div>
        {copyError ? <p className="mt-2 text-sm text-stone-700">Copy this link: {copyError}</p> : null}
      </div>
    </Card>
  );
}

function PayRunHistory({ staff, version }: { staff: Staff; version: number }) {
  const fetcher = useCallback(
    () => api.listPayRuns(staff.id),
    // version forces a reload after a new pay run or a decision.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [staff.id, version],
  );
  const { data, error, loading, reload } = useApi(fetcher);
  return (
    <Card aria-labelledby="history-title">
      <SectionTitle id="history-title">{t.staff.history}</SectionTitle>
      {loading && !data ? <Loading /> : null}
      {error ? <ErrorState message={error} onRetry={reload} /> : null}
      {data && data.length === 0 ? <EmptyState>{t.staff.historyEmpty}</EmptyState> : null}
      {data && data.length > 0 ? (
        <ul className="divide-y divide-stone-100">
          {data.map((r) => (
            <li key={r.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
              <span>
                <span className="font-medium text-stone-900">{monthLabel(r.period)}</span>
                {r.approved_at ? <span className="ml-2 text-sm text-stone-500">{formatDateTime(r.approved_at)}</span> : null}
              </span>
              <span className="flex items-center gap-3">
                <span className="tabular-nums text-stone-800">{formatMoney(r.net_minor, r.currency)}</span>
                <Pill tone={r.status === "approved" ? "good" : r.status === "rejected" ? "bad" : "warn"}>
                  {t.staff.runStatus[r.status] ?? r.status}
                </Pill>
              </span>
            </li>
          ))}
        </ul>
      ) : null}
    </Card>
  );
}

function StaffMonth({ staff, household }: { staff: Staff; household: Household }) {
  const [month, setMonth] = useState(household.today.slice(0, 7));
  const [version, setVersion] = useState(0);
  const bump = () => setVersion((v) => v + 1);

  const attendanceFetcher = useCallback(() => api.getAttendance(staff.id, month), [staff.id, month]);
  const previewFetcher = useCallback(
    () => api.getPayPreview(staff.id, month),
    // version forces a fresh preview after an attendance change.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [staff.id, month, version],
  );
  const attendance = useApi(attendanceFetcher);
  const preview = useApi(previewFetcher);

  const [adjust, setAdjust] = useState("");
  const [note, setNote] = useState("");
  const [sending, setSending] = useState(false);
  const [sendError, setSendError] = useState<string | null>(null);
  const [card, setCard] = useState<CardData | null>(null);

  async function changeDay(date: string, status: AttendanceStatus | null) {
    try {
      const res = await api.setAttendance(staff.id, date, status);
      attendance.setData((prev) =>
        prev ? { ...prev, days: prev.days.map((d) => (d.date === date ? { ...d, status: res.status, note: res.note } : d)) } : prev,
      );
      bump();
    } catch (err) {
      throw new Error(api.errorText(err));
    }
  }

  async function sendForApproval(e: FormEvent) {
    e.preventDefault();
    const adjustments = toMinor(adjust, staff.currency);
    if (adjust.trim() !== "" && adjustments === null) {
      setSendError("Enter the adjustment as a number, for example -50 or 25.");
      return;
    }
    setSending(true);
    setSendError(null);
    try {
      const created = await api.createPayRun(staff.id, {
        month,
        adjustments_minor: adjustments,
        adjustment_note: note.trim() || null,
      });
      setCard(created);
      bump();
    } catch (err) {
      setSendError(api.errorText(err));
    } finally {
      setSending(false);
    }
  }

  function moveMonth(delta: number) {
    setMonth((m) => addMonths(m, delta));
    setCard(null);
    setSendError(null);
  }

  return (
    <>
      <Card aria-labelledby="att-title">
        <SectionTitle id="att-title">{t.staff.attendance}</SectionTitle>
        <div className="mb-3 flex items-center justify-between gap-2" role="group" aria-label={t.staff.month}>
          <Button variant="secondary" size="sm" onClick={() => moveMonth(-1)} aria-label={t.staff.prevMonth}>
            <ChevronLeft className="h-4 w-4" aria-hidden />
          </Button>
          <p className="font-medium text-stone-900" aria-live="polite">
            {monthLabel(month)}
          </p>
          <Button variant="secondary" size="sm" onClick={() => moveMonth(1)} aria-label={t.staff.nextMonth}>
            <ChevronRight className="h-4 w-4" aria-hidden />
          </Button>
        </div>
        <p className="mb-3 text-sm text-stone-600">{t.staff.attendanceHelp}</p>
        {attendance.loading && !attendance.data ? <Loading /> : null}
        {attendance.error ? <ErrorState message={attendance.error} onRetry={attendance.reload} /> : null}
        {attendance.data ? <AttendanceGrid days={attendance.data.days} today={household.today} onChange={changeDay} /> : null}
      </Card>

      <Card aria-labelledby="pay-title">
        <SectionTitle id="pay-title">{t.staff.payPreview}</SectionTitle>
        {preview.loading && !preview.data ? <Loading /> : null}
        {preview.error ? <ErrorState message={preview.error} onRetry={preview.reload} /> : null}
        {preview.data ? (
          <div className={cx(preview.loading && "opacity-60")}>
            <PayBreakdown data={preview.data} />
          </div>
        ) : null}

        <form onSubmit={sendForApproval} className="mt-5 space-y-3 border-t border-stone-100 pt-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={`${t.staff.adjustment} (${staff.currency})`} htmlFor="adj-amount" help={t.staff.adjustmentHelp}>
              <input
                id="adj-amount"
                inputMode="decimal"
                className={inputClass}
                value={adjust}
                onChange={(e) => setAdjust(e.target.value)}
                placeholder="0"
              />
            </Field>
            <Field label={t.staff.adjustmentNote} htmlFor="adj-note">
              <input id="adj-note" className={inputClass} value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. Advance on the 5th" />
            </Field>
          </div>
          {sendError ? (
            <p role="alert" className="text-sm text-red-700">
              {sendError}
            </p>
          ) : null}
          <Button type="submit" busy={sending} disabled={sending}>
            {sending ? null : <Send className="h-4 w-4" aria-hidden />}
            {sending ? t.common.sending : t.staff.sendForApproval}
          </Button>
        </form>
        {card ? (
          <div className="mt-5">
            <ApprovalCard key={card.id} card={card} onDecided={bump} />
          </div>
        ) : null}
      </Card>

      <PayRunHistory staff={staff} version={version} />
    </>
  );
}

export function StaffView() {
  const household = useApi(api.getHousehold);
  const staffList = useApi(api.listStaff);
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const error = household.error ?? staffList.error;
  const loading = !household.data || !staffList.data;
  const staff = staffList.data?.find((s) => s.id === selectedId) ?? staffList.data?.[0] ?? null;

  return (
    <div className="space-y-5">
      <PageTitle>{t.staff.title}</PageTitle>
      {error ? (
        <ErrorState
          message={error}
          onRetry={() => {
            household.reload();
            staffList.reload();
          }}
        />
      ) : null}
      {loading && !error ? <Loading /> : null}
      {staffList.data && staffList.data.length === 0 ? <EmptyState>{t.staff.empty}</EmptyState> : null}
      {staffList.data && staffList.data.length > 1 ? (
        <div role="group" aria-label={t.staff.title} className="flex flex-wrap gap-2">
          {staffList.data.map((s) => (
            <Button key={s.id} size="sm" variant={s.id === staff?.id ? "primary" : "secondary"} aria-pressed={s.id === staff?.id} onClick={() => setSelectedId(s.id)}>
              {s.name}
            </Button>
          ))}
        </div>
      ) : null}
      {staff && household.data ? (
        <>
          <StaffCard staff={staff} />
          <StaffMonth key={staff.id} staff={staff} household={household.data} />
        </>
      ) : null}
    </div>
  );
}
