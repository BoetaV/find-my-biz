import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getLocale, getTranslations } from "next-intl/server";
import { connection } from "next/server";
import { Suspense } from "react";
import { PlanCards } from "@/components/plan-cards";
import { buttonVariants } from "@/components/ui/button";
import { getPlans } from "@/lib/api/server";
import { alternates } from "@/lib/alternates";
import { languageOf } from "@/lib/languages";
import { Link } from "@/lib/navigation";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Plans");
  return {
    title: t("title"),
    description: t("intro"),
    alternates: alternates(languageOf(await getLocale()), "/pricing"),
  };
}

async function Plans() {
  // The API is not running while the site is being built, so load this on request.
  await connection();
  return <PlanCards plans={await getPlans()} heading="h2" />;
}

export default function PricingPage() {
  const t = useTranslations("Plans");
  return (
    <div className="grid gap-8">
      <div className="grid max-w-2xl gap-4">
        <h1 className="text-4xl md:text-5xl">{t("title")}</h1>
        <p className="text-lg text-muted-foreground">{t("intro")}</p>
      </div>
      <Suspense fallback={<p className="min-h-80">{t("loading")}</p>}>
        <Plans />
      </Suspense>
      <section className="grid max-w-2xl gap-3 border-t pt-8">
        <h2 className="text-2xl">{t("howHeading")}</h2>
        <ul className="grid list-disc gap-2 pl-5">
          {(["monthly", "separate", "approve", "honest"] as const).map((key) => (
            <li key={key}>{t(`how.${key}`)}</li>
          ))}
        </ul>
        <Link href="/register" className={buttonVariants({ className: "justify-self-start" })}>
          {t("cta")}
        </Link>
      </section>
    </div>
  );
}
