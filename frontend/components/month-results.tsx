import { useFormatter, useTranslations } from "next-intl";
import type { components } from "@/lib/api/schema";

type Results = components["schemas"]["ResultsOut"];

const COUNTS = ["views", "whatsapp_taps", "booking_opens", "leads", "bookings"] as const;

/** Clicks, leads and bookings always stand apart: a tap is not a booking. */
export function MonthResults({ results }: { results: Results }) {
  const t = useTranslations("MonthResults");
  const ts = useTranslations("Source");
  const format = useFormatter();
  const minutes = results.reply_minutes;
  return (
    <section className="grid gap-4 rounded-xl border p-5">
      <h2 className="text-2xl">
        {t("heading", {
          month: format.dateTime(new Date(`${results.month}T12:00:00Z`), { month: "long" }),
        })}
      </h2>
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-5">
        {COUNTS.map((key) => (
          <div key={key} className="flex flex-col-reverse justify-end">
            <dt className="text-sm text-muted-foreground">{t(key)}</dt>
            <dd className="text-3xl font-bold">{results[key]}</dd>
          </div>
        ))}
      </dl>
      <p className="text-sm text-muted-foreground">{t("explain")}</p>
      {results.sources.length > 0 && (
        <ul className="divide-y">
          {results.sources.map((row) => (
            <li key={row.source} className="flex flex-wrap justify-between gap-x-4 py-2">
              <span>{ts(row.source)}</span>
              <span className="text-muted-foreground">
                {t("sourceLine", { leads: row.leads, bookings: row.bookings })}
              </span>
            </li>
          ))}
        </ul>
      )}
      {results.campaigns.length > 0 && (
        <div className="grid gap-2">
          <h3 className="font-semibold">{t("ads")}</h3>
          <ul className="divide-y">
            {results.campaigns.map((ad) => (
              <li key={ad.id} className="grid gap-1 py-3">
                <span className="font-semibold break-words">
                  {ad.name} ({ts(ad.channel)})
                </span>
                <span className="text-muted-foreground">
                  {t("adLine", {
                    views: ad.views,
                    taps: ad.whatsapp_taps,
                    opens: ad.booking_opens,
                    leads: ad.leads,
                    bookings: ad.bookings,
                  })}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {minutes !== null && (
        <p>
          {t("reply", {
            time:
              minutes < 90
                ? t("minutes", { count: minutes })
                : t("hours", { count: Math.round(minutes / 60) }),
            count: results.replies,
          })}
        </p>
      )}
    </section>
  );
}
