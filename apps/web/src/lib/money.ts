// Money helpers: amounts are integer minor units plus an ISO 4217 code.

const cache = new Map<string, Intl.NumberFormat>();

function formatter(currency: string): Intl.NumberFormat {
  const code = (currency || "USD").toUpperCase();
  let fmt = cache.get(code);
  if (!fmt) {
    try {
      fmt = new Intl.NumberFormat("en", { style: "currency", currency: code });
    } catch {
      fmt = new Intl.NumberFormat("en", { style: "currency", currency: "USD" });
    }
    cache.set(code, fmt);
  }
  return fmt;
}

/** Number of minor-unit digits for a currency (2 for USD, 0 for JPY). */
export function fractionDigits(currency: string): number {
  return formatter(currency).resolvedOptions().maximumFractionDigits ?? 2;
}

/** 56129 USD -> "$561.29". */
export function formatMoney(minor: number, currency: string): string {
  return formatter(currency).format(minor / 10 ** fractionDigits(currency));
}

/** "12.50" USD -> 1250. Returns null for an empty or invalid entry. */
export function toMinor(major: string, currency: string): number | null {
  const trimmed = major.trim();
  if (trimmed === "") return null;
  const value = Number(trimmed);
  if (!Number.isFinite(value)) return null;
  return Math.round(value * 10 ** fractionDigits(currency));
}

const shortCache = new Map<string, Intl.NumberFormat>();

/** Whole units for chart labels: 178630 USD -> "$1,786". */
export function formatMoneyShort(minor: number, currency: string): string {
  const code = (currency || "USD").toUpperCase();
  let fmt = shortCache.get(code);
  if (!fmt) {
    try {
      fmt = new Intl.NumberFormat("en", { style: "currency", currency: code, maximumFractionDigits: 0 });
    } catch {
      fmt = new Intl.NumberFormat("en", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
    }
    shortCache.set(code, fmt);
  }
  return fmt.format(minor / 10 ** fractionDigits(currency));
}

/** 4550 USD -> "45.50", for an editable amount box. */
export function toMajorText(minor: number, currency: string): string {
  const digits = fractionDigits(currency);
  return (minor / 10 ** digits).toFixed(digits);
}
