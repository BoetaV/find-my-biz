import { useTranslations } from "next-intl";
import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import type { components } from "@/lib/api/schema";
import { formatTime } from "@/lib/format";
import { cn } from "@/lib/utils";

type Props = {
  summary: components["schemas"]["BookingSummary"];
  results: components["schemas"]["ResultsOut"];
  adsWaiting: number;
};

/** What needs the owner's attention, first thing on the dashboard. */
export function BookingsOverview({ summary, results, adsWaiting }: Props) {
  const t = useTranslations("Overview");
  return (
    <section className="grid gap-4 rounded-xl border p-5">
      <h2 className="text-2xl">{t("heading")}</h2>
      {results.late_leads > 0 && (
        <p className="font-medium text-destructive">{t("late", { count: results.late_leads })}</p>
      )}
      {summary.requests > 0 && (
        <Link href="/dashboard/bookings" className={cn(buttonVariants(), "justify-self-start")}>
          {t("requests", { count: summary.requests })}
        </Link>
      )}
      {adsWaiting > 0 && (
        <Link href="/dashboard/ads" className={cn(buttonVariants(), "justify-self-start")}>
          {t("adsWaiting", { count: adsWaiting })}
        </Link>
      )}
      {summary.unfinished > 0 && (
        <Link
          href="/dashboard/bookings?view=unfinished"
          className={cn(buttonVariants({ variant: "outline" }), "justify-self-start")}
        >
          {t("unfinished", { count: summary.unfinished })}
        </Link>
      )}
      {summary.today.length === 0 ? (
        <p>{t("nothingToday")}</p>
      ) : (
        <ul className="divide-y">
          {summary.today.map((booking) => (
            <li key={booking.id} className="flex flex-wrap gap-x-4 py-3">
              <span className="font-semibold">{formatTime(booking.starts_at)}</span>
              <span className="min-w-0 break-words">
                {booking.service_name}, {booking.customer_name}, {booking.suburb}
              </span>
            </li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap gap-x-6">
        <Link
          href="/dashboard/bookings?view=upcoming"
          className="inline-flex min-h-11 items-center text-primary underline"
        >
          {t("all")}
        </Link>
        <Link
          href="/dashboard/leads"
          className="inline-flex min-h-11 items-center text-primary underline"
        >
          {t("leads")}
        </Link>
        <Link
          href="/dashboard/links"
          className="inline-flex min-h-11 items-center text-primary underline"
        >
          {t("links")}
        </Link>
        <Link
          href="/dashboard/ads"
          className="inline-flex min-h-11 items-center text-primary underline"
        >
          {t("ads")}
        </Link>
        <Link
          href="/dashboard/reviews"
          className="inline-flex min-h-11 items-center text-primary underline"
        >
          {t("reviews")}
        </Link>
        <Link
          href="/dashboard/reports"
          className="inline-flex min-h-11 items-center text-primary underline"
        >
          {t("reports")}
        </Link>
        <Link
          href="/dashboard/billing"
          className="inline-flex min-h-11 items-center text-primary underline"
        >
          {t("billing")}
        </Link>
        <Link
          href="/dashboard/time-off"
          className="inline-flex min-h-11 items-center text-primary underline"
        >
          {t("timeOff")}
        </Link>
      </div>
    </section>
  );
}
