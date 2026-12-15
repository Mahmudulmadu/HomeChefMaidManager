"use client";

import { useState } from "react";
import { Lightbulb, RefreshCw, Sunrise } from "lucide-react";
import * as api from "@/lib/api";
import type { Brief } from "@/lib/types";
import { useApi } from "@/lib/useApi";
import { formatDateTime } from "@/lib/dates";
import { t } from "@/lib/strings";
import { Button, Card, EmptyState, ErrorState, Loading } from "./ui";

// Shared across re-mounts so today's brief is generated at most once per page load.
let pendingGenerate: Promise<Brief> | null = null;

async function loadBrief(): Promise<Brief | null> {
  const brief = await api.getTodayBrief();
  if (brief) return brief;
  if (!pendingGenerate) pendingGenerate = api.generateTodayBrief();
  return pendingGenerate;
}

function BriefText({ text }: { text: string }) {
  const lines = text
    .split("\n")
    .map((l) => l.trim())
    .filter(Boolean);
  const bullets: string[] = [];
  const other: string[] = [];
  let suggestion: string | null = null;
  for (const line of lines) {
    const m = line.match(/^suggestion\s*:\s*(.*)$/i);
    if (m) suggestion = m[1];
    else if (/^[-*•]\s+/.test(line)) bullets.push(line.replace(/^[-*•]\s+/, ""));
    else other.push(line);
  }
  return (
    <div className="space-y-3">
      {other.map((l, i) => (
        <p key={`o${i}`} className="text-stone-800">
          {l}
        </p>
      ))}
      {bullets.length > 0 ? (
        <ul className="space-y-2">
          {bullets.map((b, i) => (
            <li key={`b${i}`} className="flex gap-2 text-stone-800">
              <span aria-hidden className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-500" />
              <span>{b}</span>
            </li>
          ))}
        </ul>
      ) : null}
      {suggestion ? (
        <p className="flex gap-2 rounded-xl bg-brand-50 p-3 text-brand-900">
          <Lightbulb className="mt-0.5 h-5 w-5 shrink-0" aria-hidden />
          <span>
            <span className="font-medium">{t.brief.suggestion}:</span> {suggestion}
          </span>
        </p>
      ) : null}
    </div>
  );
}

export function BriefCard() {
  const { data, error, loading, reload, setData } = useApi(loadBrief);
  const [refreshing, setRefreshing] = useState(false);
  const [refreshError, setRefreshError] = useState<string | null>(null);

  async function refresh() {
    setRefreshing(true);
    setRefreshError(null);
    try {
      setData(await api.generateTodayBrief());
    } catch (err) {
      setRefreshError(api.errorText(err));
    } finally {
      setRefreshing(false);
    }
  }

  return (
    <Card aria-labelledby="brief-title" className="bg-gradient-to-br from-white to-brand-50/50">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h2 id="brief-title" className="flex items-center gap-2 text-lg font-semibold text-stone-900">
          <Sunrise className="h-5 w-5 text-brand-600" aria-hidden />
          {t.brief.title}
        </h2>
        <Button variant="ghost" size="sm" onClick={refresh} disabled={refreshing || loading} busy={refreshing}>
          {refreshing ? null : <RefreshCw className="h-4 w-4" aria-hidden />}
          {refreshing ? t.brief.refreshing : t.common.refresh}
        </Button>
      </div>
      {loading && !data ? <Loading /> : null}
      {error && !data ? (
        <ErrorState
          message={error}
          onRetry={() => {
            pendingGenerate = null;
            reload();
          }}
        />
      ) : null}
      {!loading && !error && !data ? (
        <EmptyState action={<Button onClick={refresh}>{t.brief.generate}</Button>}>{t.brief.empty}</EmptyState>
      ) : null}
      {data ? (
        <>
          <BriefText text={data.text} />
          <p className="mt-3 text-xs text-stone-500">
            {t.brief.generatedAt} {formatDateTime(data.generated_at)}
          </p>
        </>
      ) : null}
      {refreshError ? (
        <p role="alert" className="mt-3 rounded-lg bg-red-50 p-2 text-sm text-red-800">
          {refreshError}
        </p>
      ) : null}
    </Card>
  );
}
