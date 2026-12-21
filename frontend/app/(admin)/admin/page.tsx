import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";
import { BusinessSummary } from "@/components/business-summary";
import { requireRole, sessionApi } from "@/lib/api/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Admin"))("title") };
}

async function Businesses() {
  await requireRole("admin");
  const t = await getTranslations("Admin");
  const { data } = await (await sessionApi()).GET("/api/v1/admin/businesses");
  if (!data) throw new Error("Businesses request failed");
  return (
    <>
      <p className="text-muted-foreground">{t("count", { count: data.length })}</p>
      <div className="grid gap-4 md:grid-cols-2">
        {data.map((business) => (
          <BusinessSummary key={business.id} business={business} />
        ))}
      </div>
    </>
  );
}

export default function AdminPage() {
  const t = useTranslations("Admin");
  return (
    <div className="grid gap-5">
      <h1 className="text-3xl">{t("title")}</h1>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Businesses />
      </Suspense>
    </div>
  );
}
