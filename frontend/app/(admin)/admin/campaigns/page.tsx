import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { CampaignForm } from "@/components/campaign-form";
import { CopyText, SpendForm } from "@/components/campaign-tools";
import { requireRole, sessionApi } from "@/lib/api/server";
import type { components } from "@/lib/api/schema";
import { formatDate, formatRand } from "@/lib/format";
import { siteUrl } from "@/lib/site";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Campaigns"))("title") };
}

function Campaign({ campaign }: { campaign: components["schemas"]["CampaignOut"] }) {
  const t = useTranslations("Campaigns");
  const ts = useTranslations("Source");
  const { business_slug: slug, code, cost_per_booking_cents: cost } = campaign;
  return (
    <li className="grid gap-4 rounded-xl border p-5">
      <div className="grid gap-1">
        <h2 className="text-xl break-words">{campaign.name}</h2>
        <p className="text-muted-foreground">
          {campaign.business_name}, {ts(campaign.channel)}, {formatDate(campaign.starts_on)} –{" "}
          {formatDate(campaign.ends_on)}
        </p>
      </div>
      <CopyText label={t("bookLink")} text={`${siteUrl()}/b/${slug}?c=${code}`} />
      <CopyText label={t("whatsappLink")} text={`${siteUrl()}/w/${slug}?c=${code}`} />
      <CopyText label={t("nativeText")} text={t("nativeMessage", { code })} />
      <p>
        {t("counts", {
          views: campaign.views,
          taps: campaign.whatsapp_taps,
          leads: campaign.leads,
          bookings: campaign.bookings,
        })}
      </p>
      <p>
        {t("money", {
          budget: formatRand(campaign.budget_cents),
          spend: formatRand(campaign.spend_cents),
        })}{" "}
        {cost === null
          ? t("noCost")
          : t("cost", { cost: formatRand(cost), count: campaign.bookings })}
      </p>
      <SpendForm id={campaign.id} cents={campaign.spend_cents} />
    </li>
  );
}

async function Campaigns() {
  await requireRole("admin");
  const client = await sessionApi();
  const [campaigns, businesses] = await Promise.all([
    client.GET("/api/v1/admin/campaigns", { params: { query: { limit: 100 } } }),
    client.GET("/api/v1/admin/businesses", {
      params: { query: { status: "active", limit: 100 } },
    }),
  ]);
  if (!campaigns.data || !businesses.data) throw new Error("Campaigns request failed");
  const t = await getTranslations("Campaigns");
  return (
    <>
      <details className="rounded-xl border px-4">
        <summary className="flex min-h-14 cursor-pointer items-center justify-between font-semibold">
          {t("new")}
        </summary>
        <CampaignForm
          businesses={businesses.data.items
            .map(({ id, name }) => ({ id, name }))
            .sort((a, b) => a.name.localeCompare(b.name))}
        />
      </details>
      {campaigns.data.items.length === 0 ? (
        <p className="rounded-xl bg-muted p-5">{t("empty")}</p>
      ) : (
        <ul className="grid gap-4">
          {campaigns.data.items.map((campaign) => (
            <Campaign key={campaign.id} campaign={campaign} />
          ))}
        </ul>
      )}
    </>
  );
}

export default function CampaignsPage() {
  const t = useTranslations("Campaigns");
  return (
    <div className="grid max-w-3xl gap-5">
      <h1 className="text-3xl">{t("title")}</h1>
      <p>{t("intro")}</p>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Campaigns />
      </Suspense>
    </div>
  );
}
