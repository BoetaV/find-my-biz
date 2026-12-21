import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { BusinessSummary } from "@/components/business-summary";
import { requireRole, sessionApi } from "@/lib/api/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Dashboard"))("title") };
}

async function OwnBusiness() {
  const user = await requireRole("owner");
  const t = await getTranslations("Dashboard");
  const { data: business, response } = await (await sessionApi()).GET("/api/v1/owner/business");
  if (!business && response.status !== 404) throw new Error("Business request failed");
  return (
    <>
      <p className="text-lg break-words text-muted-foreground">
        {t("greeting", { name: user.name })}
      </p>
      {business ? (
        <BusinessSummary business={business} />
      ) : (
        <p className="rounded-lg bg-muted p-4">{t("empty")}</p>
      )}
    </>
  );
}

export default function DashboardPage() {
  const t = useTranslations("Dashboard");
  return (
    <div className="grid gap-5">
      <h1 className="text-3xl">{t("title")}</h1>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <OwnBusiness />
      </Suspense>
    </div>
  );
}
