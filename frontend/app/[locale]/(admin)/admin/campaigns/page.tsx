import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { Suspense } from "react";
import { CampaignForm } from "@/components/campaign-form";
import { DemoBadge } from "@/components/demo-badge";
import { requireRole, sessionApi } from "@/lib/api/server";
import type { components } from "@/lib/api/schema";
import { formatDate } from "@/lib/format";

type Props = PageProps<"/[locale]/admin/campaigns">;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Campaigns"))("title") };
}

function Campaign({ campaign }: { campaign: components["schemas"]["CampaignOut"] }) {
  const t = useTranslations("Campaigns");
  const ts = useTranslations("Source");
  return (
    <li className="grid gap-2 rounded-xl border p-5">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
        <h2 className="min-w-0 text-xl break-words">
          <Link
            href={`/admin/campaigns/${campaign.id}`}
            className="inline-flex min-h-11 items-center text-primary underline"
          >
            {campaign.name}
          </Link>
        </h2>
        {campaign.is_demo && <DemoBadge />}
        <span className="rounded-sm bg-secondary px-2 py-0.5 text-sm">
          {t(`states.${campaign.state}`)}
        </span>
      </div>
      <p className="text-muted-foreground">
        {campaign.business_name}, {t(`kinds.${campaign.kind}`)}, {ts(campaign.channel)},{" "}
        {formatDate(campaign.starts_on)} – {formatDate(campaign.ends_on)}
      </p>
      {campaign.approved_at && (
        <p>
          {t("counts", {
            views: campaign.views,
            taps: campaign.whatsapp_taps,
            leads: campaign.leads,
            bookings: campaign.bookings,
          })}
        </p>
      )}
    </li>
  );
}

async function Campaigns({ searchParams }: Pick<Props, "searchParams">) {
  await requireRole("admin");
  // The overview links to the ads that owners want changed.
  const status = (await searchParams).status === "changes" ? "changes" : undefined;
  const client = await sessionApi();
  const [campaigns, businesses] = await Promise.all([
    client.GET("/api/v1/admin/campaigns", { params: { query: { status, limit: 100 } } }),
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
      {status && (
        <Link
          href="/admin/campaigns"
          className="inline-flex min-h-11 items-center justify-self-start text-primary underline"
        >
          {t("all")}
        </Link>
      )}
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

export default function CampaignsPage({ searchParams }: Props) {
  const t = useTranslations("Campaigns");
  return (
    <div className="grid max-w-3xl gap-5">
      <h1 className="text-3xl">{t("title")}</h1>
      <p>{t("intro")}</p>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Campaigns searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
