import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { type ReactNode, Suspense } from "react";
import { AddToList } from "@/components/admin-actions";
import { buttonVariants } from "@/components/ui/button";
import { requireRole, sessionApi } from "@/lib/api/server";
import { cn } from "@/lib/utils";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("AdminOverview"))("title") };
}

function CountList({ rows, empty }: { rows: [label: string, count: number][]; empty: string }) {
  if (rows.length === 0) return <p>{empty}</p>;
  return (
    <ul className="max-w-md divide-y rounded-xl border">
      {rows.map(([label, count]) => (
        <li key={label} className="flex justify-between gap-4 px-4 py-2">
          <span className="min-w-0 break-words">{label}</span>
          <span className="font-semibold">{count}</span>
        </li>
      ))}
    </ul>
  );
}

function Block({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <section className="grid min-w-0 gap-3">
      <h2 className="text-2xl">{title}</h2>
      {hint && <p>{hint}</p>}
      {children}
    </section>
  );
}

async function Overview() {
  await requireRole("admin");
  const { data } = await (await sessionApi()).GET("/api/v1/admin/overview");
  if (!data) throw new Error("Overview request failed");
  const t = await getTranslations("AdminOverview");
  const tp = await getTranslations("Prospects");
  const stages = data.stages.filter(({ count }) => count > 0);
  return (
    <div className="grid gap-10">
      <div className="flex flex-wrap gap-2">
        <Link
          href="/admin/prospects?due=1"
          className={cn(buttonVariants({ variant: data.due_today ? "default" : "outline" }))}
        >
          {t("due", { count: data.due_today })}
        </Link>
        {data.second_trades > 0 && (
          <Link href="/admin" className={cn(buttonVariants())}>
            {t("secondTrades", { count: data.second_trades })}
          </Link>
        )}
        {data.ads_to_change > 0 && (
          <Link href="/admin/campaigns?status=changes" className={cn(buttonVariants())}>
            {t("adsToChange", { count: data.ads_to_change })}
          </Link>
        )}
        {data.reports_to_write > 0 && (
          <Link href="/admin/reports" className={cn(buttonVariants())}>
            {t("reportsToWrite", { count: data.reports_to_write })}
          </Link>
        )}
        {data.invoices_overdue > 0 && (
          <Link href="/admin/billing?show=overdue" className={cn(buttonVariants())}>
            {t("overdue", { count: data.invoices_overdue })}
          </Link>
        )}
        {data.payments_to_check > 0 && (
          <Link href="/admin/billing" className={cn(buttonVariants())}>
            {t("paymentsToCheck", { count: data.payments_to_check })}
          </Link>
        )}
        {data.reviews_reported > 0 && (
          <Link href="/admin/reviews" className={cn(buttonVariants())}>
            {t("reviewsReported", { count: data.reviews_reported })}
          </Link>
        )}
      </div>
      {data.whatsapp && (
        <p>
          {t("whatsapp", {
            sent: data.whatsapp.sent,
            limit: data.whatsapp.limit,
            lost: data.whatsapp.not_delivered,
          })}
        </p>
      )}
      <Block title={t("coverage")} hint={t("coverageHint", { target: data.coverage_target })}>
        {/* Focusable, so people without a mouse can scroll it too. */}
        <div
          role="region"
          aria-label={t("coverage")}
          tabIndex={0}
          className="overflow-x-auto rounded-xl border"
        >
          <table className="w-full text-left">
            <thead className="bg-muted">
              <tr>
                <th scope="col" className="p-3">
                  {t("town")}
                </th>
                {data.core_trades.map((trade) => (
                  <th key={trade} scope="col" className="p-3">
                    {trade}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y">
              {data.coverage.map((row) => (
                <tr key={row.town}>
                  <th scope="row" className="p-3 font-semibold">
                    {row.town}
                  </th>
                  {row.counts.map((count, index) => (
                    <td
                      key={data.core_trades[index]}
                      className={cn("p-3", count >= data.coverage_target && "font-bold")}
                    >
                      {t("ofTarget", { count, target: data.coverage_target })}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Block>
      <Block title={t("missed")} hint={t("missedHint")}>
        <CountList
          rows={data.missed_searches.map(({ trade, place, count }) => [
            t("tradeIn", { trade, place }),
            count,
          ])}
          empty={t("noMissed")}
        />
      </Block>
      <Block title={t("typed")} hint={t("typedHint")}>
        {data.typed_services.length === 0 ? (
          <p>{t("noTyped")}</p>
        ) : (
          <ul className="max-w-2xl divide-y rounded-xl border">
            {data.typed_services.map(({ count, ...job }) => (
              <li
                key={`${job.trade_slug} ${job.name}`}
                className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-2"
              >
                <span className="min-w-0 flex-1 break-words">
                  {t("typedRow", job)}
                  <span className="block text-sm text-muted-foreground">
                    {t("typedCount", { count })}
                  </span>
                </span>
                <AddToList {...job} />
              </li>
            ))}
          </ul>
        )}
      </Block>
      <Block title={t("stages")}>
        <CountList
          rows={stages.map(({ stage, count }) => [tp(`stages.${stage}`), count])}
          empty={t("noProspects")}
        />
      </Block>
      <Block title={t("towns")}>
        <CountList
          rows={data.towns.map(({ name, count }) => [name, count])}
          empty={t("noProspects")}
        />
      </Block>
    </div>
  );
}

export default function OverviewPage() {
  const t = useTranslations("AdminOverview");
  return (
    <div className="grid gap-6">
      <h1 className="text-3xl">{t("title")}</h1>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Overview />
      </Suspense>
    </div>
  );
}
