import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getLocale, getTranslations } from "next-intl/server";
import { connection } from "next/server";
import { Suspense } from "react";
import { SearchForm } from "@/components/search-form";
import { getSearchOptions } from "@/lib/api/server";
import { alternates } from "@/lib/alternates";
import { languageOf } from "@/lib/languages";
import { Link } from "@/lib/navigation";
import { serviceName } from "@/lib/service-names";
import { tradeName } from "@/lib/trade-names";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Services");
  return {
    title: t("title"),
    description: t("intro"),
    alternates: alternates(languageOf(await getLocale()), "/services"),
  };
}

type Props = { searchParams: Promise<{ trade?: string }> };

// The API is not running while the site is being built, so this loads on request.
async function Catalogue({ searchParams }: Props) {
  await connection();
  const t = await getTranslations("Services");
  const language = languageOf(await getLocale());
  const options = await getSearchOptions().catch(() => null);
  if (!options) return <p role="alert">{t("error")}</p>;
  const asked = (await searchParams).trade;
  // Only a trade we know fills in the form.
  const trade = options.categories
    .flatMap((category) => category.trades)
    .find((item) => item.slug === asked)?.slug;
  return (
    <>
      <div id="search" className="scroll-mt-4">
        <SearchForm key={trade ?? ""} {...options} trade={trade} />
      </div>
      <nav aria-label={t("groups")} className="flex flex-wrap gap-x-5 gap-y-1">
        {options.categories.map((category) => (
          <a
            key={category.slug}
            href={`#${category.slug}`}
            className="inline-flex min-h-11 items-center text-primary underline"
          >
            {tradeName(language, category)}
          </a>
        ))}
      </nav>
      {options.categories.map((category) => (
        <section key={category.slug} id={category.slug} className="grid scroll-mt-4 gap-6">
          <h2 className="border-t-3 border-primary pt-4 text-3xl">
            {tradeName(language, category)}
          </h2>
          <div className="grid gap-x-10 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
            {category.trades.map((item) => {
              const name = tradeName(language, item);
              return (
                <section
                  key={item.slug}
                  id={item.slug}
                  className="grid scroll-mt-4 content-start gap-2"
                >
                  <h3 className="text-xl font-bold">{name}</h3>
                  {item.services.length > 0 && (
                    <ul className="grid list-disc gap-1 pl-5 leading-normal text-muted-foreground">
                      {item.services.map((service) => (
                        <li key={service.id}>{serviceName(language, service.name)}</li>
                      ))}
                    </ul>
                  )}
                  <Link
                    href={`/services?trade=${item.slug}#search`}
                    className="inline-flex min-h-11 items-center justify-self-start font-semibold text-primary underline"
                  >
                    {t("find")}
                    <span className="sr-only"> ({name})</span>
                  </Link>
                </section>
              );
            })}
          </div>
        </section>
      ))}
    </>
  );
}

export default function ServicesPage(props: Props) {
  const t = useTranslations("Services");
  return (
    <div className="grid gap-8">
      <div className="grid max-w-2xl gap-4">
        <h1 className="text-4xl md:text-5xl">{t("title")}</h1>
        <p className="text-lg text-muted-foreground">{t("intro")}</p>
      </div>
      <Suspense fallback={<p className="min-h-96">{t("loading")}</p>}>
        <Catalogue {...props} />
      </Suspense>
    </div>
  );
}
