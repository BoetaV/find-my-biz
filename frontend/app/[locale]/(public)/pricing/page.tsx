import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getLocale, getTranslations } from "next-intl/server";
import { connection } from "next/server";
import { Suspense } from "react";
import { buttonVariants } from "@/components/ui/button";
import { getPlans } from "@/lib/api/server";
import { formatRand } from "@/lib/format";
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

function Plan({ name, price, points }: { name: string; price: string; points: string[] }) {
  return (
    <li className="grid content-start gap-3 border-t-2 border-highlight pt-4">
      <h2 className="text-2xl">{name}</h2>
      <p className="text-lg font-semibold">{price}</p>
      <ul className="grid list-disc gap-1 pl-5">
        {points.map((point) => (
          <li key={point}>{point}</li>
        ))}
      </ul>
    </li>
  );
}

async function Plans() {
  // The API is not running while the site is being built, so load this on request.
  await connection();
  const plans = await getPlans();
  const t = await getTranslations("Plans");
  return (
    <ul className="grid gap-x-10 gap-y-8 md:grid-cols-3">
      <Plan
        name={t("names.free")}
        price={t("perMonth", { price: formatRand(0) })}
        points={[t("free.page"), t("free.bookings"), t("free.leads")]}
      />
      {plans.map(({ plan, price_cents, min_ad_cents }) => (
        <Plan
          key={plan}
          name={t(`names.${plan}`)}
          price={t("perMonth", { price: formatRand(price_cents) })}
          points={[
            t("allOfFree"),
            t(`short.${plan}`),
            t("report"),
            t("plusAds", { min: formatRand(min_ad_cents) }),
          ]}
        />
      ))}
    </ul>
  );
}

export default function PricingPage() {
  const t = useTranslations("Plans");
  return (
    <div className="grid gap-8">
      <div className="grid max-w-2xl gap-4">
        <h1 className="text-4xl leading-tight">{t("title")}</h1>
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
