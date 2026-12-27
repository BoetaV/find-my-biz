import { useTranslations } from "next-intl";
import type { components } from "@/lib/api/schema";
import { formatRand } from "@/lib/format";
import { formatMonth } from "@/lib/month";

const COUNTS = ["views", "whatsapp_taps", "booking_opens", "leads", "bookings"] as const;

/** One phone screen: the numbers, each ad, and two plain sentences. */
export function MonthReport({ report }: { report: components["schemas"]["ReportOut"] }) {
  const t = useTranslations("Report");
  const tm = useTranslations("MonthResults");
  const ts = useTranslations("Source");
  const cost = report.cost_per_booking_cents;
  return (
    <section className="grid gap-5 rounded-xl border p-5">
      <h2 className="text-2xl">{t("heading", { month: formatMonth(report.month) })}</h2>
      <dl className="grid grid-cols-2 gap-4 sm:grid-cols-5">
        {COUNTS.map((key) => (
          <div key={key} className="flex flex-col-reverse justify-end">
            <dt className="text-sm text-muted-foreground">{tm(key)}</dt>
            <dd className="text-3xl font-bold">{report[key]}</dd>
          </div>
        ))}
      </dl>
      {(report.spend_cents > 0 || cost !== null) && (
        <p>
          {t("money", { spend: formatRand(report.spend_cents) })}{" "}
          {cost === null
            ? t("noCost")
            : t("cost", { cost: formatRand(cost), count: report.ad_bookings })}
        </p>
      )}
      {(["worked", "next"] as const).map((key) => {
        const words = key === "worked" ? report.worked : report.next_change;
        return (
          words && (
            <div key={key}>
              <h3 className="font-semibold">{t(key)}</h3>
              <p className="break-words">{words}</p>
            </div>
          )
        );
      })}
      <div className="grid gap-2">
        <h3 className="font-semibold">{t("ads")}</h3>
        {report.ads.length === 0 && <p>{t("noAds")}</p>}
        <ul className="divide-y empty:hidden">
          {report.ads.map((ad) => (
            <li key={ad.id} className="grid gap-1 py-3">
              <span className="font-semibold break-words">
                {ad.name} ({ts(ad.channel)})
              </span>
              <span className="text-muted-foreground">
                {[
                  ad.kind === "ad" && t("adSpend", { spend: formatRand(ad.spend_cents) }),
                  ad.reach !== null && t("reach", { count: ad.reach }),
                  ad.link_clicks !== null && t("clicks", { count: ad.link_clicks }),
                  tm("adLine", {
                    views: ad.views,
                    taps: ad.whatsapp_taps,
                    opens: ad.booking_opens,
                    leads: ad.leads,
                    bookings: ad.bookings,
                  }),
                ]
                  .filter(Boolean)
                  .join(", ")}
              </span>
            </li>
          ))}
        </ul>
      </div>
      <p className="text-sm text-muted-foreground">
        {tm("explain")} {t("live")}
      </p>
    </section>
  );
}
