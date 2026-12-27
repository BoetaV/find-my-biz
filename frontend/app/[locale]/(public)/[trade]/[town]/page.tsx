import type { Metadata } from "next";
import { getLocale, getTranslations } from "next-intl/server";
import { notFound } from "next/navigation";
import { BusinessCard } from "@/components/business-card";
import { SearchForm } from "@/components/search-form";
import { buttonVariants } from "@/components/ui/button";
import { getSearchOptions, PAGE_SIZE, searchBusinesses } from "@/lib/api/server";
import { cn } from "@/lib/utils";
import { alternates } from "@/lib/alternates";
import { languageOf, pathIn } from "@/lib/languages";
import { Link } from "@/lib/navigation";
import { serviceName } from "@/lib/service-names";
import { tradeName } from "@/lib/trade-names";

// Wait for the data instead of showing a loading state. A missing page is sent with "noindex".
export const instant = false;

type Props = PageProps<"/[locale]/[trade]/[town]">;

async function load({ params, searchParams }: Props) {
  const [{ trade, town }, query] = await Promise.all([params, searchParams]);
  const page = Math.min(Math.max(Number.parseInt(String(query.page ?? "1"), 10) || 1, 1), 500);
  const wanted = typeof query.service === "string" ? query.service.slice(0, 80) : undefined;
  const result = await searchBusinesses(trade, town, wanted, page);
  if (!result) notFound();
  return { result, page, path: `/${trade}/${town}` };
}

export async function generateMetadata(props: Props): Promise<Metadata> {
  const { result, page, path } = await load(props);
  const t = await getTranslations("Results");
  const language = languageOf(await getLocale());
  const trade = tradeName(language, result.trade);
  const names = { trade, place: result.place.name };
  const service = result.service && serviceName(language, result.service.name);
  const title = service ? t("serviceTitle", { ...names, service }) : t("title", names);
  const description = t("description", { ...names, trade: trade.toLowerCase() });
  return {
    title,
    description,
    alternates: alternates(language, path),
    robots: result.indexable && page === 1 ? undefined : { index: false },
    openGraph: { title, description, url: pathIn(language, path), images: ["/opengraph-image"] },
  };
}

export default async function ResultsPage(props: Props) {
  const { result, page, path } = await load(props);
  const t = await getTranslations("Results");
  const options = await getSearchOptions();
  const { trade, place } = result;
  const language = languageOf(await getLocale());
  const name = tradeName(language, trade);
  const service = result.service && serviceName(language, result.service.name);
  const link = (to: { service?: string; page?: number }) => {
    const query = new URLSearchParams(
      Object.entries(to).flatMap(([key, value]) => (value ? [[key, String(value)]] : [])),
    ).toString();
    return query ? `${path}?${query}` : path;
  };
  const lastPage = Math.max(1, Math.ceil(result.total / PAGE_SIZE));
  return (
    <div className="grid gap-8">
      <div className="grid gap-2">
        <h1 className="text-3xl break-words md:text-4xl">
          {service
            ? t("serviceTitle", { service, trade: name, place: place.name })
            : t("title", { trade: name, place: place.name })}
        </h1>
        {place.aliases.length > 0 && (
          <p className="text-muted-foreground">
            {t("formerly", { names: place.aliases.join(", ") })}
          </p>
        )}
      </div>

      {(result.services.length > 1 || service) && (
        <nav aria-labelledby="choose-service" className="grid gap-3">
          <h2 id="choose-service" className="text-xl">
            {t("chooseService")}
          </h2>
          <ul className="flex flex-wrap gap-2">
            {[null, ...result.services].map((item) => {
              const chosen = item?.slug === result.service?.slug;
              return (
                <li key={item?.slug ?? ""}>
                  <Link
                    href={link({ service: item?.slug })}
                    aria-current={chosen ? "true" : undefined}
                    className={cn(
                      buttonVariants({ variant: chosen ? "default" : "outline" }),
                      "h-auto min-h-11 whitespace-normal",
                    )}
                  >
                    {item ? serviceName(language, item.name) : t("allServices")}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
      )}

      {result.total > 0 ? (
        <section className="grid gap-4">
          <p className="text-muted-foreground">
            {t("count", { count: result.total })}. {t("order")}
          </p>
          <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {result.businesses.map((business) => (
              <BusinessCard key={business.slug} business={business} />
            ))}
          </ul>
          {lastPage > 1 && (
            <nav className="flex gap-3">
              {page > 1 && (
                <Link
                  href={link({ service: result.service?.slug, page: page - 1 })}
                  className={cn(buttonVariants({ variant: "outline" }))}
                >
                  {t("previous")}
                </Link>
              )}
              {page < lastPage && (
                <Link
                  href={link({ service: result.service?.slug, page: page + 1 })}
                  className={cn(buttonVariants({ variant: "outline" }))}
                >
                  {t("next")}
                </Link>
              )}
            </nav>
          )}
        </section>
      ) : (
        <section className="grid gap-3 rounded-xl bg-muted p-5">
          <p className="text-lg font-semibold">
            {service
              ? t("emptyService", { service, place: place.name })
              : t("empty", { trade: name.toLowerCase(), place: place.name })}
          </p>
          {result.nearby.length > 0 && (
            <>
              <p>{t("nearby")}</p>
              <ul className="flex flex-wrap gap-2">
                {result.nearby.map((town) => (
                  <li key={town.slug}>
                    <Link
                      href={`/${trade.slug}/${town.slug}${result.service ? `?service=${result.service.slug}` : ""}`}
                      className={cn(buttonVariants({ variant: "outline" }))}
                    >
                      {town.name}
                    </Link>
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
      )}

      <section className="grid gap-4">
        <h2 className="text-2xl">{t("again")}</h2>
        <SearchForm
          key={path}
          {...options}
          trade={trade.slug}
          place={place.name}
          province={options.places.find(({ slug }) => slug === place.slug)?.province ?? undefined}
        />
      </section>
    </div>
  );
}
