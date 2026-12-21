import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getLocale, getTranslations } from "next-intl/server";
import { connection } from "next/server";
import { Suspense } from "react";
import { SearchForm } from "@/components/search-form";
import { buttonVariants } from "@/components/ui/button";
import { getSearchOptions } from "@/lib/api/server";
import { alternates } from "@/lib/alternates";
import { languageOf } from "@/lib/languages";
import { Link } from "@/lib/navigation";
import { tradeName } from "@/lib/trade-names";

export async function generateMetadata(): Promise<Metadata> {
  return { alternates: alternates(languageOf(await getLocale()), "/") };
}

async function Search() {
  // The API is not running while the site is being built, so load this on request.
  await connection();
  const t = await getTranslations();
  const language = languageOf(await getLocale());
  const options = await getSearchOptions().catch(() => null);
  if (!options) return <p role="alert">{t("Search.unavailable")}</p>;
  return (
    <div className="grid gap-12">
      <SearchForm {...options} />
      <section className="grid gap-6">
        <h2 className="text-2xl">{t("Home.tradesHeading")}</h2>
        <div className="grid gap-x-10 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
          {options.categories.map((category) => (
            <section key={category.slug} className="border-t-2 border-highlight pt-3">
              <h3 className="mb-2 font-heading text-lg font-bold">
                {tradeName(language, category)}
              </h3>
              <p className="leading-relaxed text-muted-foreground">
                {category.trades.map((trade) => tradeName(language, trade)).join(", ")}
              </p>
            </section>
          ))}
        </div>
      </section>
    </div>
  );
}

export default function HomePage() {
  const t = useTranslations("Home");
  return (
    <div className="grid gap-8 md:gap-10">
      <div className="grid max-w-2xl gap-4">
        <h1 className="text-4xl leading-tight md:text-5xl">{t("heading")}</h1>
        <p className="text-lg text-muted-foreground">{t("intro")}</p>
      </div>
      <Suspense fallback={<p className="min-h-screen">{t("loading")}</p>}>
        <Search />
      </Suspense>
      <section className="grid justify-items-start gap-3 border-t pt-8">
        <h2 className="text-2xl">{t("ctaHeading")}</h2>
        <p>{t("ctaBody")}</p>
        <Link href="/register" className={buttonVariants()}>
          {t("cta")}
        </Link>
        <Link href="/pricing" className="inline-flex min-h-11 items-center text-primary underline">
          {t("prices")}
        </Link>
      </section>
    </div>
  );
}
