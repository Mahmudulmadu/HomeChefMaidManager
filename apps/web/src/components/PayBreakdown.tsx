import type { PayBreakdown as PayBreakdownData } from "@/lib/types";
import { formatMoney } from "@/lib/money";
import { monthLabel } from "@/lib/dates";
import { t } from "@/lib/strings";
import type { AttendanceStatus } from "@/lib/types";

/** Deterministic pay lines from the API: the web never computes pay. */
export function PayBreakdown({ data }: { data: PayBreakdownData }) {
  const counts = Object.entries(data.attendance_counts).filter(([, n]) => n > 0);
  return (
    <div className="space-y-4">
      <p className="text-sm text-stone-600">
        {data.staff_name} · {monthLabel(data.period)}
      </p>
      <table className="w-full text-left">
        <caption className="sr-only">Pay lines</caption>
        <tbody className="divide-y divide-stone-100">
          {data.lines.filter((line) => line.label.trim().toLowerCase() !== "net pay").map((line, i) => (
            <tr key={`${line.label}-${i}`}>
              <th scope="row" className="py-2 pr-3 font-normal text-stone-700">
                {line.label}
              </th>
              <td className={`py-2 text-right tabular-nums ${line.amount_minor < 0 ? "text-red-700" : "text-stone-900"}`}>
                {formatMoney(line.amount_minor, data.currency)}
              </td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr className="border-t-2 border-stone-300">
            <th scope="row" className="pt-3 text-base font-semibold text-stone-900">
              {t.pay.net}
            </th>
            <td className="pt-3 text-right text-lg font-semibold tabular-nums text-brand-800">
              {formatMoney(data.net_minor, data.currency)}
            </td>
          </tr>
        </tfoot>
      </table>
      {data.adjustment_note ? <p className="text-sm text-stone-600">{data.adjustment_note}</p> : null}
      <div>
        <h4 className="text-sm font-medium text-stone-700">{t.pay.counts}</h4>
        <ul className="mt-2 flex flex-wrap gap-2 text-sm">
          {counts.length === 0 ? <li className="text-stone-500">—</li> : null}
          {counts.map(([status, n]) => (
            <li key={status} className="rounded-lg bg-stone-100 px-2 py-1 text-stone-700">
              {t.attendance[status as AttendanceStatus] ?? status}: <span className="font-medium tabular-nums">{n}</span>
            </li>
          ))}
          <li className="rounded-lg bg-stone-100 px-2 py-1 text-stone-700">
            {t.pay.unpaidDays}: <span className="font-medium tabular-nums">{data.unpaid_days}</span>
          </li>
          <li className="rounded-lg bg-stone-100 px-2 py-1 text-stone-700">
            {t.pay.daysInMonth}: <span className="font-medium tabular-nums">{data.days_in_month}</span>
          </li>
        </ul>
      </div>
      <div className="rounded-xl bg-stone-50 p-3 text-sm text-stone-700">
        <p className="font-medium text-stone-800">{t.pay.rule}</p>
        <p className="mt-1 whitespace-pre-line">{data.rule}</p>
      </div>
    </div>
  );
}
