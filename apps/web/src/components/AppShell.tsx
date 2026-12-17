"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { ChefHat, CookingPot, House, Info, MessageCircle, Settings, Users, Wallet } from "lucide-react";
import { t } from "@/lib/strings";
import { cx } from "./ui";

const NAV = [
  { href: "/", label: t.nav.home, Icon: House },
  { href: "/chat/", label: t.nav.chat, Icon: MessageCircle },
  { href: "/kitchen/", label: t.nav.kitchen, Icon: CookingPot },
  { href: "/budget/", label: t.nav.budget, Icon: Wallet },
  { href: "/staff/", label: t.nav.staff, Icon: Users },
  { href: "/settings/", label: t.nav.settings, Icon: Settings },
];

function normalise(path: string): string {
  return path.length > 1 ? path.replace(/\/+$/, "") : path;
}

// Links use prefetch={false}: in a static export the per-segment prefetch files
// are requested under names a plain static host does not serve (404 noise).
// Navigation itself loads each page's index.txt, which works.

/** Employer layout: side nav on desktop, bottom tab bar on mobile. */
export function AppShell({ children }: { children: ReactNode }) {
  const pathname = normalise(usePathname() ?? "/");
  const isActive = (href: string) => normalise(href) === pathname;

  return (
    <div className="min-h-dvh md:flex">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-white focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <aside className="hidden md:sticky md:top-0 md:flex md:h-dvh md:w-60 md:shrink-0 md:flex-col md:border-r md:border-stone-200 md:bg-white md:px-4 md:py-6">
        <Brand />
        <nav aria-label={t.nav.main} className="mt-8">
          <ul className="space-y-1">
            {NAV.map(({ href, label, Icon }) => (
              <li key={href}>
                <Link prefetch={false}
                  href={href}
                  aria-current={isActive(href) ? "page" : undefined}
                  className={cx(
                    "flex items-center gap-3 rounded-xl px-3 py-2.5 font-medium",
                    isActive(href) ? "bg-brand-50 text-brand-800" : "text-stone-600 hover:bg-stone-100 hover:text-stone-900",
                  )}
                >
                  <Icon className="h-5 w-5" aria-hidden />
                  {label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
        <p className="mt-auto text-xs text-stone-400">{t.settings.credit}</p>
      </aside>

      <header className="sticky top-0 z-30 border-b border-stone-200 bg-[#faf7f2]/95 px-4 py-3 backdrop-blur md:hidden">
        <Brand />
      </header>

      <main id="main" className="mx-auto w-full max-w-3xl flex-1 px-4 pb-28 pt-5 md:px-8 md:pb-12 md:pt-8">
        <SampleDataNote />
        {children}
      </main>

      <nav
        aria-label={t.nav.main}
        className="fixed inset-x-0 bottom-0 z-40 border-t border-stone-200 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur md:hidden"
      >
        <ul className="grid grid-cols-6">
          {NAV.map(({ href, label, Icon }) => (
            <li key={href}>
              <Link prefetch={false}
                href={href}
                aria-current={isActive(href) ? "page" : undefined}
                className={cx(
                  "flex min-h-14 flex-col items-center justify-center gap-0.5 text-xs font-medium",
                  isActive(href) ? "text-brand-700" : "text-stone-500",
                )}
              >
                <Icon className={cx("h-6 w-6", isActive(href) && "stroke-[2.5]")} aria-hidden />
                {label}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  );
}

/** A thin note that the household is sample data (also on the Sathi page). */
export function SampleDataNote() {
  return (
    <p className="mb-4 flex items-center gap-1.5 rounded-lg border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-900">
      <Info className="h-3.5 w-3.5 shrink-0" aria-hidden />
      {t.sample.banner}
    </p>
  );
}

function Brand() {
  return (
    <Link prefetch={false} href="/" className="flex items-center gap-2 text-stone-900">
      <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white">
        <ChefHat className="h-5 w-5" aria-hidden />
      </span>
      <span>
        <span className="block font-semibold leading-tight">{t.appName}</span>
        <span className="block text-xs text-stone-500">{t.tagline}</span>
      </span>
    </Link>
  );
}
