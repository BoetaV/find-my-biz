import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { AdAnswer } from "@/components/ad-answer";
import { AdPreview } from "@/components/ad-preview";
import { requireRole, sessionApi } from "@/lib/api/server";
import type { components } from "@/lib/api/schema";
import { formatDate, formatDay, formatRand } from "@/lib/format";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Ads"))("title") };
}

function Ad({ ad }: { ad: components["schemas"]["OwnerCampaignOut"] }) {
  const t = useTranslations("Ads");
  const ts = useTranslations("Source");
  return (
    <li className="grid gap-3 rounded-xl border p-4">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
        <h2 className="min-w-0 text-xl break-words">{ad.name}</h2>
        <span className="rounded-sm bg-secondary px-2 py-0.5 text-sm">
          {t(`states.${ad.state}`)}
        </span>
      </div>
      <AdPreview ad={ad} />
      <ul>
        <li>{t("where", { channel: ts(ad.channel) })}</li>
        <li>{t("dates", { from: formatDate(ad.starts_on), to: formatDate(ad.ends_on) })}</li>
        <li>
          {ad.kind === "post" ? t("free") : t("budget", { budget: formatRand(ad.budget_cents) })}
        </li>
        {ad.spend_cents > 0 && <li>{t("spent", { spend: formatRand(ad.spend_cents) })}</li>}
      </ul>
      {ad.owner_note && (
        <p className="border-l-4 border-highlight pl-3 break-words">
          {t("yourNote", { note: ad.owner_note })}
        </p>
      )}
      {ad.approved_at && <p>{t("approvedOn", { date: formatDay(ad.approved_at) })}</p>}
      {ad.state === "sent" && ad.sent_at && <AdAnswer id={ad.id} sentAt={ad.sent_at} />}
    </li>
  );
}

async function Ads() {
  await requireRole("owner");
  const { data, response } = await (await sessionApi()).GET("/api/v1/owner/campaigns");
  if (response.status === 404) redirect("/dashboard"); // no business yet
  if (!data) throw new Error("Ads request failed");
  const t = await getTranslations("Ads");
  if (data.length === 0) return <p className="rounded-xl bg-muted p-5">{t("empty")}</p>;
  return (
    <ul className="grid gap-4">
      {data.map((ad) => (
        <Ad key={ad.id} ad={ad} />
      ))}
    </ul>
  );
}

export default function AdsPage() {
  const t = useTranslations("Ads");
  return (
    <div className="mx-auto grid w-full max-w-3xl gap-6">
      <Link
        href="/dashboard"
        className="inline-flex min-h-11 items-center justify-self-start text-primary underline"
      >
        {t("back")}
      </Link>
      <h1 className="text-3xl">{t("title")}</h1>
      <p>{t("intro")}</p>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Ads />
      </Suspense>
    </div>
  );
}
