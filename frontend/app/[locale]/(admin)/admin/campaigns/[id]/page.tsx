import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { AdPreview } from "@/components/ad-preview";
import { CampaignForm } from "@/components/campaign-form";
import { CampaignActions, CopyText, FiguresForm } from "@/components/campaign-tools";
import { DemoBadge } from "@/components/demo-badge";
import { requireRole, sessionApi } from "@/lib/api/server";
import { formatDate, formatRand } from "@/lib/format";
import { formatMonth } from "@/lib/month";
import { siteUrl } from "@/lib/site";

type Props = PageProps<"/[locale]/admin/campaigns/[id]">;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Campaigns"))("title") };
}

async function Campaign({ params }: Pick<Props, "params">) {
  await requireRole("admin");
  const { id } = await params;
  const client = await sessionApi();
  const { data: campaign, response } = await client.GET("/api/v1/admin/campaigns/{campaign_id}", {
    params: { path: { campaign_id: id } },
  });
  if (response.status === 404 || response.status === 422) notFound();
  if (!campaign) throw new Error("Campaign request failed");
  const business = campaign.can_edit
    ? await client.GET("/api/v1/admin/businesses/{business_id}", {
        params: { path: { business_id: campaign.business_id } },
      })
    : undefined;
  const t = await getTranslations("Campaigns");
  const ts = await getTranslations("Source");
  const { business_slug: slug, code, cost_per_booking_cents: cost } = campaign;
  const approved = campaign.approved_at !== null;
  return (
    <>
      <header className="grid gap-1">
        <h1 className="text-3xl break-words">{campaign.name}</h1>
        <p className="text-muted-foreground">
          {campaign.business_name}, {t(`kinds.${campaign.kind}`)}, {ts(campaign.channel)},{" "}
          {formatDate(campaign.starts_on)} – {formatDate(campaign.ends_on)}
        </p>
        <p className="flex flex-wrap items-center gap-2 font-semibold">
          {t(`states.${campaign.state}`)}
          {campaign.is_demo && <DemoBadge />}
        </p>
      </header>
      {campaign.owner_note && (
        <p className="border-l-4 border-highlight pl-3 break-words">
          {t("ownerNote", { note: campaign.owner_note })}
        </p>
      )}
      {campaign.message ? <AdPreview ad={campaign} /> : <p>{t("noText")}</p>}
      <CampaignActions key={campaign.state} campaign={campaign} />
      {business?.data && (
        <details className="rounded-xl border px-4" open={campaign.state === "changes"}>
          <summary className="flex min-h-14 cursor-pointer items-center justify-between font-semibold">
            {t("edit")}
          </summary>
          {campaign.state !== "draft" && <p className="pb-4">{t("editHint")}</p>}
          <CampaignForm businesses={[]} campaign={campaign} photos={business.data.photos} />
        </details>
      )}
      <section className="grid gap-4">
        <h2 className="text-2xl">{t("linksHeading")}</h2>
        {approved ? (
          <>
            <CopyText label={t("bookLink")} text={`${siteUrl()}/b/${slug}?c=${code}`} />
            <CopyText label={t("whatsappLink")} text={`${siteUrl()}/w/${slug}?c=${code}`} />
            <CopyText label={t("nativeText")} text={t("nativeMessage", { code })} />
          </>
        ) : (
          <p>{t("linksLater")}</p>
        )}
      </section>
      {approved && (
        <section className="grid gap-3">
          <h2 className="text-2xl">{t("resultsHeading")}</h2>
          <p>
            {t("counts", {
              views: campaign.views,
              taps: campaign.whatsapp_taps,
              leads: campaign.leads,
              bookings: campaign.bookings,
            })}
          </p>
          {campaign.kind === "ad" && (
            <p>
              {t("money", {
                budget: formatRand(campaign.budget_cents),
                spend: formatRand(campaign.spend_cents),
              })}{" "}
              {cost === null
                ? t("noCost")
                : t("cost", { cost: formatRand(cost), count: campaign.bookings })}
            </p>
          )}
        </section>
      )}
      {campaign.months.length > 0 && (
        <section className="grid gap-4">
          <h2 className="text-2xl">{t("figures")}</h2>
          <p>{t("figuresHint")}</p>
          <ul className="divide-y empty:hidden">
            {campaign.figures.map((row) => (
              <li key={row.month} className="py-2">
                {[
                  t("figuresLine", {
                    month: formatMonth(row.month),
                    spend: formatRand(row.spend_cents),
                  }),
                  row.reach !== null && t("reachPart", { count: row.reach }),
                  row.link_clicks !== null && t("clicksPart", { count: row.link_clicks }),
                ]
                  .filter(Boolean)
                  .join(", ")}
              </li>
            ))}
          </ul>
          <FiguresForm campaign={campaign} />
        </section>
      )}
    </>
  );
}

export default function CampaignPage({ params }: Props) {
  const t = useTranslations("Campaigns");
  return (
    <div className="grid max-w-3xl gap-6">
      <Link
        href="/admin/campaigns"
        className="inline-flex min-h-11 items-center justify-self-start text-primary underline"
      >
        {t("back")}
      </Link>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Campaign params={params} />
      </Suspense>
    </div>
  );
}
