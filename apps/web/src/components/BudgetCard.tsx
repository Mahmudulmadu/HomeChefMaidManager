"use client";

import Link from "next/link";
import { ArrowRight, Wallet } from "lucide-react";
import * as api from "@/lib/api";
import { useApi, useReloadOnDataChange } from "@/lib/useApi";
import { formatMoney } from "@/lib/money";
import { t } from "@/lib/strings";
import { LevelIcon, Meter, StatusLabel } from "./BudgetMeter";
import { Card, ErrorState, Loading, SectionTitle } from "./ui";

const getThisMonth = () => api.getBudget();

/** Home: this month's spending against the budget, and the warnings that matter. */
export function BudgetCard() {
  const { data, error, loading, reload } = useApi(getThisMonth);
  useReloadOnDataChange(reload);
  const money = (v: number) => formatMoney(v, data?.currency ?? "USD");
  const warnings = (data?.insights ?? []).filter((i) => i.level !== "info").slice(0, 2);

  return (
    <Card aria-labelledby="budget-home-title">
      <SectionTitle
        id="budget-home-title"
        action={
          <Link prefetch={false} href="/budget/" className="flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline">
            {t.budget.homeOpen} <ArrowRight className="h-4 w-4" aria-hidden />
          </Link>
        }
      >
        <span className="flex items-center gap-2">
          <Wallet className="h-5 w-5 text-brand-600" aria-hidden />
          {t.budget.homeTitle}
        </span>
      </SectionTitle>
      {loading && !data ? <Loading /> : null}
      {error ? <ErrorState message={error} onRetry={reload} /> : null}
      {data ? (
        <>
          <p>
            <span className="text-2xl font-semibold tracking-tight text-stone-900">{money(data.total_spent_minor)}</span>{" "}
            <span className="text-stone-600">
              {data.total_limit_minor ? t.budget.ofBudget(money(data.total_limit_minor)) : t.budget.noBudget}
            </span>
          </p>
          <div className="mt-3">
            <Meter
              size="lg"
              spent={data.total_spent_minor}
              limit={data.total_limit_minor}
              projected={data.projected_total_minor}
              status={data.total_status}
              label={`${t.budget.homeTitle}: ${money(data.total_spent_minor)}, ${t.budget.status[data.total_status]}`}
            />
          </div>
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
            <StatusLabel status={data.total_status} />
            <span className="text-sm text-stone-500">
              {t.budget.dayOf(data.days_elapsed, data.days_in_month)}
              {data.projected_total_minor !== null ? ` · ${t.budget.projectedNote(money(data.projected_total_minor))}` : ""}
            </span>
          </div>
          {warnings.length > 0 ? (
            <ul className="mt-3 space-y-2 border-t border-stone-100 pt-3">
              {warnings.map((i, n) => (
                <li key={n} className="flex gap-2 text-sm text-stone-800">
                  <LevelIcon level={i.level} />
                  <span>{i.text}</span>
                </li>
              ))}
            </ul>
          ) : null}
        </>
      ) : null}
    </Card>
  );
}
