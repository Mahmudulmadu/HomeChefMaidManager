import { Pill } from "./ui";
import { t } from "@/lib/strings";

/** Red at 1 day or less, amber at 3 days or less; always with text. */
export function ExpiryBadge({ daysLeft }: { daysLeft: number | null }) {
  if (daysLeft === null) return <Pill>{t.kitchen.noExpiry}</Pill>;
  const label =
    daysLeft < 0 ? t.expiry.expired : daysLeft === 0 ? t.expiry.today : daysLeft === 1 ? t.expiry.tomorrow : t.expiry.inDays(daysLeft);
  const tone = daysLeft <= 1 ? "bad" : daysLeft <= 3 ? "warn" : "neutral";
  return <Pill tone={tone}>{label}</Pill>;
}
