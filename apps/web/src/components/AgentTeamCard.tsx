"use client";

import { Network } from "lucide-react";
import * as api from "@/lib/api";
import { useApi } from "@/lib/useApi";
import { t } from "@/lib/strings";
import { Card, ErrorState, Loading, Pill, SectionTitle } from "./ui";

/** Settings: the employer-side AI team (llm/team.py) and the model each agent uses. */
export function AgentTeamCard() {
  const team = useApi(api.getAgentTeam);
  return (
    <Card aria-labelledby="team-title">
      <SectionTitle id="team-title">
        <span className="inline-flex items-center gap-2">
          <Network className="h-5 w-5 text-brand-700" aria-hidden />
          {t.settings.team}
        </span>
      </SectionTitle>
      {team.loading && !team.data ? <Loading /> : null}
      {team.error ? <ErrorState message={team.error} onRetry={team.reload} /> : null}
      {team.data ? (
        <>
          <p className="text-sm text-stone-600">{team.data.mode === "single" ? t.settings.teamSingle : t.settings.teamIntro}</p>
          <ul className="mt-3 divide-y divide-stone-100">
            {team.data.agents.map((a) => (
              <li key={a.key} className="flex items-start justify-between gap-3 py-2.5">
                <div className="min-w-0">
                  <p className="font-medium text-stone-900">{a.label}</p>
                  <p className="text-sm text-stone-600">{a.purpose.charAt(0).toUpperCase() + a.purpose.slice(1)}</p>
                </div>
                <span className="shrink-0 whitespace-nowrap">
                  <Pill tone={a.tier === "strong" ? "brand" : "good"}>{t.settings.tiers[a.tier]}</Pill>
                </span>
              </li>
            ))}
          </ul>
          <p className="mt-2 text-sm text-stone-500">{t.settings.teamAlso}</p>
        </>
      ) : null}
    </Card>
  );
}
