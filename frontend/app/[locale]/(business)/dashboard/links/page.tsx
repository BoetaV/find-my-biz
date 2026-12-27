import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { CopyText } from "@/components/campaign-tools";
import { buttonVariants } from "@/components/ui/button";
import { whatsappClass } from "@/components/whatsapp-button";
import { getOwnBusiness, requireRole, sessionApi } from "@/lib/api/server";
import type { components } from "@/lib/api/schema";
import { siteUrl } from "@/lib/site";
import { cn } from "@/lib/utils";

const QR = "/api/v1/owner/links/qr.svg";
type OwnLink = components["schemas"]["LinkOut"];

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Links"))("title") };
}

function LinkCard({ link }: { link: OwnLink }) {
  const t = useTranslations("Links");
  const tr = useTranslations("MonthResults");
  const channel = link.channel as "facebook" | "whatsapp" | "qr";
  return (
    <li className="grid gap-4 rounded-xl border p-5">
      <h2 className="text-2xl">{t(`channels.${channel}.title`)}</h2>
      <p>{t(`channels.${channel}.how`)}</p>
      {channel === "qr" ? (
        <div className="flex flex-wrap items-center gap-5">
          {/* Drawn for this owner only, so it does not go through the image cache. */}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={QR} alt={t("qrAlt")} width={200} height={200} className="border" />
          <a
            href={QR}
            download="khangela-qr.svg"
            className={buttonVariants({ variant: "outline" })}
          >
            {t("download")}
          </a>
        </div>
      ) : (
        <>
          <CopyText label={t("page")} text={link.page_url} />
          {link.whatsapp_url && <CopyText label={t("chat")} text={link.whatsapp_url} />}
        </>
      )}
      {channel === "whatsapp" && (
        <a
          href={`https://wa.me/?text=${encodeURIComponent(t("shareText", { link: link.page_url }))}`}
          rel="noreferrer"
          className={cn(whatsappClass, "justify-self-start")}
        >
          {t("share")}
        </a>
      )}
      <p className="border-t pt-3">
        <strong>{t("soFar")}</strong>{" "}
        {tr("adLine", {
          views: link.views,
          taps: link.whatsapp_taps,
          opens: link.booking_opens,
          leads: link.leads,
          bookings: link.bookings,
        })}
      </p>
    </li>
  );
}

async function Links() {
  await requireRole("owner");
  const business = await getOwnBusiness();
  if (!business) redirect("/dashboard");
  const t = await getTranslations("Links");
  if (business.status !== "active") return <p>{t("notLive")}</p>;
  // Makes the links the first time, and gives the same ones after that.
  const { data } = await (await sessionApi()).PUT("/api/v1/owner/links");
  if (!data) throw new Error("Links request failed");
  return (
    <>
      {new URL(siteUrl()).hostname === "localhost" && (
        <p className="rounded-xl bg-secondary p-4 font-medium">{t("local")}</p>
      )}
      <ul className="grid gap-5">
        {data.map((link) => (
          <LinkCard key={link.channel} link={link} />
        ))}
      </ul>
    </>
  );
}

export default function LinksPage() {
  const t = useTranslations("Links");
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
        <Links />
      </Suspense>
    </div>
  );
}
