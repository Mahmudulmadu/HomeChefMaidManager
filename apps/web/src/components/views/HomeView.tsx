"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowRight, CalendarDays, ClipboardCheck, Clock, UserRound } from "lucide-react";
import * as api from "@/lib/api";
import type { ApprovalCard as CardData, AttendanceStatus, Staff } from "@/lib/types";
import { useApi, useReloadOnDataChange } from "@/lib/useApi";
import { formatLongDay } from "@/lib/dates";
import { formatQty } from "@/lib/units";
import { t } from "@/lib/strings";
import { ApprovalCard, MealList } from "@/components/ApprovalCard";
import { BriefCard } from "@/components/BriefCard";
import { BudgetCard } from "@/components/BudgetCard";
import { ExpiryBadge } from "@/components/ExpiryBadge";
import { STATUS_STYLE } from "@/components/AttendanceGrid";
import { EventsCard } from "@/components/EventsCard";
import { TasksCard } from "@/components/TasksCard";
import { Card, EmptyState, ErrorState, Loading, Pill, SectionTitle, cx } from "@/components/ui";

const QUICK: AttendanceStatus[] = ["present", "absent", "half_day", "day_off"];

function Approvals() {
  const { data, error, loading, reload } = useApi(api.listApprovals);
  // Keep decided cards visible until the next reload, so the new status is seen.
  const [decided, setDecided] = useState<Record<number, CardData>>({});
  return (
    <Card aria-labelledby="approvals-title">
      <SectionTitle id="approvals-title">
        <span className="flex items-center gap-2">
          <ClipboardCheck className="h-5 w-5 text-brand-600" aria-hidden />
          {t.home.approvals}
          {data && data.length > 0 ? <Pill tone="warn">{data.filter((c) => (decided[c.id] ?? c).status === "pending").length} waiting</Pill> : null}
        </span>
      </SectionTitle>
      {loading && !data ? <Loading /> : null}
      {error ? <ErrorState message={error} onRetry={reload} /> : null}
      {data && data.length === 0 ? (
        <EmptyState action={<Link prefetch={false} href="/chat/" className="font-medium text-brand-700 underline underline-offset-4">{t.home.planInChat}</Link>}>
          {t.home.approvalsEmpty}
        </EmptyState>
      ) : null}
      {data && data.length > 0 ? (
        <div className="space-y-4">
          {data.map((c) => (
            <ApprovalCard key={c.id} card={c} onDecided={(card) => setDecided((d) => ({ ...d, [card.id]: card }))} />
          ))}
        </div>
      ) : null}
    </Card>
  );
}

function UseSoon() {
  const { data, error, loading, reload } = useApi(api.listInventory);
  const soon = (data ?? []).filter((i) => i.days_left !== null && i.days_left <= 3);
  return (
    <Card aria-labelledby="soon-title">
      <SectionTitle
        id="soon-title"
        action={
          <Link prefetch={false} href="/kitchen/" className="flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline">
            {t.home.viewKitchen} <ArrowRight className="h-4 w-4" aria-hidden />
          </Link>
        }
      >
        <span className="flex items-center gap-2">
          <Clock className="h-5 w-5 text-brand-600" aria-hidden />
          {t.home.useSoon}
        </span>
      </SectionTitle>
      {loading && !data ? <Loading /> : null}
      {error ? <ErrorState message={error} onRetry={reload} /> : null}
      {data && soon.length === 0 ? <EmptyState>{t.home.useSoonEmpty}</EmptyState> : null}
      {soon.length > 0 ? (
        <ul className="divide-y divide-stone-100">
          {soon.map((i) => (
            <li key={i.id} className="flex items-center justify-between gap-3 py-2.5">
              <span>
                <span className="font-medium capitalize text-stone-900">{i.name}</span>
                <span className="ml-2 text-sm text-stone-500">
                  {formatQty(i.quantity, i.unit)} · {t.kitchen.locations[i.location] ?? i.location}
                </span>
              </span>
              <ExpiryBadge daysLeft={i.days_left} />
            </li>
          ))}
        </ul>
      ) : null}
    </Card>
  );
}

function TodayMeals({ today }: { today: string | undefined }) {
  const { data, error, loading, reload } = useApi(api.getCurrentMealPlan);
  useReloadOnDataChange(reload); // a meal plan approved on this page
  const meals = data && today ? data.meals.filter((m) => m.date === today) : [];
  return (
    <Card aria-labelledby="meals-title">
      <SectionTitle id="meals-title">
        <span className="flex items-center gap-2">
          <CalendarDays className="h-5 w-5 text-brand-600" aria-hidden />
          {t.home.meals}
        </span>
      </SectionTitle>
      {loading || !today ? <Loading /> : null}
      {error ? <ErrorState message={error} onRetry={reload} /> : null}
      {!loading && today && !error && meals.length === 0 ? (
        <EmptyState action={<Link prefetch={false} href="/chat/" className="font-medium text-brand-700 underline underline-offset-4">{t.home.planInChat}</Link>}>
          {t.home.mealsEmpty}
        </EmptyState>
      ) : null}
      {meals.length > 0 ? <MealList meals={meals} /> : null}
    </Card>
  );
}

function StaffRow({ staff, today }: { staff: Staff; today: string }) {
  const [status, setStatus] = useState<AttendanceStatus | null>(staff.today_status);
  const [saving, setSaving] = useState<AttendanceStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function choose(s: AttendanceStatus) {
    setSaving(s);
    setError(null);
    try {
      const res = await api.setAttendance(staff.id, today, s);
      setStatus(res.status);
    } catch (err) {
      setError(api.errorText(err));
    } finally {
      setSaving(null);
    }
  }

  return (
    <li className="py-3">
      <div className="flex items-center justify-between gap-3">
        <p className="flex items-center gap-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-brand-100 text-brand-800">
            <UserRound className="h-5 w-5" aria-hidden />
          </span>
          <span>
            <span className="block font-medium text-stone-900">{staff.name}</span>
            <span className="block text-sm capitalize text-stone-500">{staff.role}</span>
          </span>
        </p>
        <span aria-live="polite">
          <Pill tone={status === "absent" ? "bad" : status === "half_day" ? "warn" : status ? "good" : "neutral"}>
            {status ? t.attendance[status] : `${t.notRecorded} (present)`}
          </Pill>
        </span>
      </div>
      <div role="group" aria-label={`${t.home.quickStatus}: ${staff.name}`} className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {QUICK.map((s) => (
          <button
            key={s}
            type="button"
            disabled={saving !== null}
            aria-pressed={status === s}
            onClick={() => choose(s)}
            className={cx(
              "min-h-10 rounded-xl border px-2 text-sm font-medium disabled:opacity-60",
              status === s ? cx(STATUS_STYLE[s], "ring-2 ring-stone-800") : "border-stone-200 bg-white text-stone-700 hover:bg-stone-50",
            )}
          >
            {saving === s ? t.common.saving : t.attendance[s]}
          </button>
        ))}
      </div>
      {error ? (
        <p role="alert" className="mt-2 text-sm text-red-700">
          {error}
        </p>
      ) : null}
    </li>
  );
}

function StaffToday({ today }: { today: string | undefined }) {
  const { data, error, loading, reload } = useApi(api.listStaff);
  return (
    <Card aria-labelledby="staff-title">
      <SectionTitle
        id="staff-title"
        action={
          <Link prefetch={false} href="/staff/" className="flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline">
            {t.nav.staff} <ArrowRight className="h-4 w-4" aria-hidden />
          </Link>
        }
      >
        <span className="flex items-center gap-2">
          <UserRound className="h-5 w-5 text-brand-600" aria-hidden />
          {t.home.staff}
        </span>
      </SectionTitle>
      {(loading && !data) || !today ? <Loading /> : null}
      {error ? <ErrorState message={error} onRetry={reload} /> : null}
      {data && data.length === 0 ? <EmptyState>{t.home.staffEmpty}</EmptyState> : null}
      {data && data.length > 0 && today ? (
        <ul className="divide-y divide-stone-100">
          {data.map((s) => (
            <StaffRow key={`${s.id}-${s.today_status}`} staff={s} today={today} />
          ))}
        </ul>
      ) : null}
    </Card>
  );
}

export function HomeView() {
  const household = useApi(api.getHousehold);
  const today = household.data?.today;
  return (
    <div className="space-y-5">
      <header>
        <p className="text-sm font-medium text-brand-700">{household.data?.name ?? t.appName}</p>
        <h1 className="text-2xl font-semibold tracking-tight text-stone-900">{today ? formatLongDay(today) : t.home.title}</h1>
      </header>
      {household.error ? <ErrorState message={household.error} onRetry={household.reload} /> : null}
      <BriefCard />
      <Approvals />
      <TasksCard />
      <EventsCard today={today} />
      <UseSoon />
      <TodayMeals today={today} />
      <StaffToday today={today} />
      <BudgetCard />
    </div>
  );
}
