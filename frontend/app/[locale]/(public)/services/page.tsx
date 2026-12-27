import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getLocale, getTranslations } from "next-intl/server";
import { connection } from "next/server";
import { Suspense } from "react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { getSearchOptions, getTradesIn } from "@/lib/api/server";
import { alternates } from "@/lib/alternates";
import { languageOf, pathIn } from "@/lib/languages";
import { Link } from "@/lib/navigation";
import { tradeName } from "@/lib/trade-names";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Services");
  return {
    title: t("title"),
    description: t("intro"),
    // Every town is one address, so search engines keep only the page itself.
    alternates: alternates(languageOf(await getLocale()), "/services"),
  };
}

type Props = { searchParams: Promise<{ province?: string; town?: string }> };

const select = "h-12 w-full min-w-0 rounded-lg border border-input bg-background px-3 text-base";

// The API is not running while the site is being built, so this loads on request.
async function Browse({ searchParams }: Props) {
  await connection();
  const t = await getTranslations("Services");
  const ts = await getTranslations("Search");
  const language = languageOf(await getLocale());
  const options = await getSearchOptions().catch(() => null);
  if (!options) return <p role="alert">{t("error")}</p>;
  const { places } = options;
  const query = await searchParams;
  const town = places.find(({ slug, kind }) => slug === query.town && kind === "town");
  const provinces = places.filter(({ kind }) => kind === "province");
  const province =
    town?.province ??
    provinces.find(({ slug }) => slug === query.province)?.slug ??
    (provinces.length === 1 ? provinces[0]?.slug : undefined);
  const districts = places.filter(
    ({ kind, province: inside }) =>
      (kind === "metro" || kind === "district") && (!province || inside === province),
  );
  const towns = Object.groupBy(
    places.filter(({ kind }) => kind === "town"),
    ({ parent_slug }) => parent_slug ?? "",
  );
  const found = town ? await getTradesIn(town.slug).catch(() => undefined) : null;

  return (
    <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_20rem]">
      {/* First on a phone, on the right on a wide screen. */}
      <form
        action={pathIn(language, "/services")}
        className="grid gap-3.5 rounded-xl bg-muted p-5 lg:sticky lg:top-4 lg:col-start-2 lg:row-start-1"
      >
        <h2 className="text-xl font-bold">{t("whereHeading")}</h2>
        <div className="grid gap-2">
          <Label htmlFor="province" className="font-semibold">
            {ts("province")}
          </Label>
          <select
            id="province"
            name="province"
            required
            defaultValue={province ?? ""}
            className={select}
          >
            <option value="" disabled>
              {ts("provincePlaceholder")}
            </option>
            {provinces.map((item) => (
              <option key={item.slug} value={item.slug}>
                {item.name}
              </option>
            ))}
          </select>
        </div>
        <div className="grid gap-2">
          <Label htmlFor="town" className="font-semibold">
            {t("town")}
          </Label>
          <select
            key={town?.slug ?? ""}
            id="town"
            name="town"
            required
            defaultValue={town?.slug ?? ""}
            className={select}
          >
            <option value="" disabled>
              {t("townPlaceholder")}
            </option>
            {districts.map((district) => (
              <optgroup key={district.slug} label={district.name}>
                {(towns[district.slug] ?? []).map((item) => (
                  <option key={item.slug} value={item.slug}>
                    {item.aliases[0] ? `${item.name} (${item.aliases[0]})` : item.name}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </div>
        <Button type="submit" variant="highlight">
          {t("show")}
        </Button>
      </form>

      <section aria-live="polite" className="grid gap-6 lg:col-start-1 lg:row-start-1">
        {!town || found === null ? (
          <div className="grid gap-2">
            <h2 className="text-2xl">{t("chooseHeading")}</h2>
            <p className="text-muted-foreground">{t("chooseText")}</p>
          </div>
        ) : found === undefined ? (
          <p role="alert">{t("error")}</p>
        ) : found.categories.length === 0 ? (
          <div className="grid gap-2">
            <h2 className="text-2xl">{t("inTown", { town: town.name })}</h2>
            <p>{t("empty", { town: town.name })}</p>
          </div>
        ) : (
          <>
            <h2 className="text-2xl">{t("inTown", { town: town.name })}</h2>
            {found.categories.map((category) => (
              <section key={category.slug} className="grid gap-3">
                <h3 className="border-t-3 border-primary pt-3 text-xl font-bold">
                  {tradeName(language, category)}
                </h3>
                <ul className="grid gap-3 sm:grid-cols-2">
                  {category.trades.map((trade) => (
                    <li key={trade.slug}>
                      <Link
                        href={`/${trade.slug}/${town.slug}`}
                        className="flex min-h-14 items-center justify-between gap-3 rounded-lg border bg-background px-4 py-3 font-semibold hover:border-primary hover:text-primary"
                      >
                        {tradeName(language, trade)}
                        <span className="shrink-0 text-sm font-normal text-muted-foreground">
                          {t("count", { count: trade.count })}
                        </span>
                      </Link>
                    </li>
                  ))}
                </ul>
              </section>
            ))}
          </>
        )}
      </section>
    </div>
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
        <Browse {...props} />
      </Suspense>
    </div>
  );
}
