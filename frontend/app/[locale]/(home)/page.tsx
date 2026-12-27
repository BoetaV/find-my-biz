import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getLocale, getTranslations } from "next-intl/server";
import { connection } from "next/server";
import { Fragment, Suspense } from "react";
import { PlanCards } from "@/components/plan-cards";
import { SearchForm } from "@/components/search-form";
import { buttonVariants } from "@/components/ui/button";
import { getPlans, getSearchOptions } from "@/lib/api/server";
import { alternates } from "@/lib/alternates";
import { languageOf } from "@/lib/languages";
import { Link } from "@/lib/navigation";
import { tradeName } from "@/lib/trade-names";
import { cn } from "@/lib/utils";

export async function generateMetadata(): Promise<Metadata> {
  return { alternates: alternates(languageOf(await getLocale()), "/") };
}

const box = "rounded-xl bg-background p-5 text-foreground";

// The API is not running while the site is being built, so these parts load on request.
async function Search() {
  await connection();
  const t = await getTranslations("Search");
  const options = await getSearchOptions().catch(() => null);
  if (!options) {
    return (
      <p role="alert" className={box}>
        {t("unavailable")}
      </p>
    );
  }
  return <SearchForm {...options} className={box} />;
}

async function Trades() {
  await connection();
  const t = await getTranslations("Home");
  const language = languageOf(await getLocale());
  const options = await getSearchOptions().catch(() => null);
  if (!options) return <p>{t("error")}</p>;
  return (
    <div className="grid gap-x-10 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
      {options.categories.map((category) => (
        <section key={category.slug} className="border-t-3 border-primary pt-4">
          <h3 className="mb-2 text-xl font-bold">{tradeName(language, category)}</h3>
          <p className="leading-normal text-muted-foreground">
            {category.trades.map((trade, index) => (
              <Fragment key={trade.slug}>
                {index > 0 && ", "}
                <Link
                  href={`/services#${trade.slug}`}
                  className="underline decoration-border underline-offset-4 hover:text-primary hover:decoration-primary"
                >
                  {tradeName(language, trade)}
                </Link>
              </Fragment>
            ))}
          </p>
        </section>
      ))}
    </div>
  );
}

async function Prices() {
  await connection();
  const plans = await getPlans().catch(() => null);
  const t = await getTranslations("Plans");
  if (plans) return <PlanCards plans={plans} heading="h3" />;
  return (
    <Link href="/pricing" className="text-primary underline">
      {t("title")}
    </Link>
  );
}

/** A picture of a listing, made of text. It is not a real business, so nothing can be tapped. */
function ExampleListing() {
  const t = useTranslations("Home.example");
  const time = "flex-1 rounded-md py-2.5 text-center text-sm font-bold";
  const button = "rounded-lg border-2 py-2.5 text-center font-bold";
  return (
    <div
      aria-hidden="true"
      className="grid w-full max-w-sm gap-4 justify-self-center rounded-2xl bg-background p-6 text-foreground lg:justify-self-end"
    >
      <p className="flex justify-between gap-3 text-sm font-semibold text-muted-foreground">
        <span>{t("label")}</span>
        <span>Kariega</span>
      </p>
      <div className="flex items-center gap-3.5">
        <svg viewBox="0 0 64 64" className="size-15 shrink-0 text-foreground">
          <rect width="64" height="64" rx="14" className="fill-highlight" />
          <path
            d="M14 24h22a10 10 0 0 1 10 10v4M14 18v12M28 24v-8M22 16h12M41 40h10"
            fill="none"
            stroke="currentColor"
            strokeWidth="5"
            strokeLinecap="round"
          />
          <path d="M46 45c3 4 4 5 4 7a4 4 0 0 1-8 0c0-2 1-3 4-7Z" fill="currentColor" />
        </svg>
        <div className="min-w-0">
          <p className="text-xl leading-tight font-bold">{t("name")}</p>
          <p className="text-muted-foreground">{t("services")}</p>
        </div>
      </div>
      <div className="grid gap-2.5">
        <p className="text-sm font-semibold">{t("day")}</p>
        <div className="flex gap-2">
          <span className={cn(time, "bg-muted")}>08:00</span>
          <span className={cn(time, "bg-primary text-primary-foreground")}>10:30</span>
          <span className={cn(time, "bg-muted")}>14:00</span>
        </div>
      </div>
      <p className={cn(button, "border-highlight bg-highlight")}>{t("request")}</p>
      <p className={cn(button, "border-whatsapp text-whatsapp")}>{t("whatsapp")}</p>
    </div>
  );
}

/** Shows what a report looks like. It has no numbers, because these are not real results. */
function ExampleReport() {
  const t = useTranslations("Home.report");
  return (
    <div className="grid w-full max-w-md gap-5 self-start justify-self-center rounded-2xl bg-primary p-7 lg:justify-self-end">
      <div>
        <p className="text-sm font-semibold text-on-primary-soft">{t("label")}</p>
        <p className="mt-1 text-xl font-bold">{t("title")}</p>
      </div>
      {(
        [
          ["taps", "w-full bg-chart-soft"],
          ["leads", "w-3/5 bg-background"],
          ["bookings", "w-1/3 bg-highlight"],
        ] as const
      ).map(([key, bar]) => (
        <div key={key} className="grid gap-2 font-semibold">
          <p>{t(key)}</p>
          <div className={cn("h-4 rounded-full", bar)} />
        </div>
      ))}
      <p className="text-on-primary-soft">{t("note")}</p>
    </div>
  );
}

export default function HomePage() {
  const t = useTranslations("Home");
  const tp = useTranslations("Plans");
  const title = "text-3xl md:text-[2.875rem] md:leading-[1.08]";
  return (
    <>
      <section className="bg-primary text-primary-foreground">
        <div className="container-page grid items-center gap-x-16 gap-y-10 py-10 md:py-18 lg:grid-cols-[1fr_auto]">
          <div className="grid min-w-0 gap-6">
            <h1 className="text-[clamp(2.5rem,6.2vw,4.625rem)] leading-none">{t("heading")}</h1>
            <p className="max-w-xl text-lg text-on-primary-soft">{t("intro")}</p>
            <Suspense fallback={<p className={cn(box, "min-h-85 md:min-h-48.5")}>{t("loading")}</p>}>
              <Search />
            </Suspense>
          </div>
          <ExampleListing />
        </div>
      </section>

      <section id="trades" className="container-page grid gap-9 py-14 md:py-20">
        <h2 className={title}>{t("tradesHeading")}</h2>
        <Suspense fallback={<p className="min-h-96">{t("loading")}</p>}>
          <Trades />
        </Suspense>
        <Link
          href="/services"
          className={buttonVariants({ variant: "outline", className: "justify-self-start" })}
        >
          {t("allServices")}
        </Link>
      </section>

      <section className="bg-muted">
        <div className="container-page grid gap-8 py-14 md:py-18">
          <h2 className={title}>{t("stepsHeading")}</h2>
          <ol className="grid gap-x-10 gap-y-7 md:grid-cols-3">
            {(["search", "choose", "book"] as const).map((key, index) => (
              <li key={key} className="flex gap-4">
                <span
                  aria-hidden="true"
                  className="font-heading text-[2.75rem] leading-none font-extrabold text-primary"
                >
                  {index + 1}
                </span>
                <div>
                  <h3 className="mb-1.5 text-xl font-bold">{t(`steps.${key}.title`)}</h3>
                  <p className="text-muted-foreground">{t(`steps.${key}.text`)}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section id="business" className="bg-foreground text-background">
        <div className="container-page grid gap-x-18 gap-y-12 py-14 md:py-21 lg:grid-cols-[1fr_20rem]">
          <div className="grid min-w-0 gap-8">
            <h2 className={title}>{t("businessHeading")}</h2>
            <div>
              {(["page", "bookings", "whatsapp", "ads", "results"] as const).map((key) => (
                <div
                  key={key}
                  className="grid gap-x-7 gap-y-1.5 border-t border-on-dark-line py-4.5 sm:grid-cols-[12rem_1fr]"
                >
                  <h3 className="text-xl leading-tight font-bold">{t(`business.${key}.title`)}</h3>
                  <p className="text-on-dark-soft">{t(`business.${key}.text`)}</p>
                </div>
              ))}
            </div>
          </div>
          <ExampleReport />
        </div>
      </section>

      <section id="pricing" className="container-page grid gap-9 py-14 md:py-21">
        <div className="grid gap-3.5">
          <h2 className={title}>{t("pricesHeading")}</h2>
          <p className="text-lg text-muted-foreground">{t("pricesIntro")}</p>
        </div>
        <Suspense fallback={<p className="min-h-96">{tp("loading")}</p>}>
          <Prices />
        </Suspense>
        <p className="rounded-xl bg-muted px-7 py-6">{tp("how.separate")}</p>
      </section>

      <section className="bg-highlight">
        <div className="container-page flex flex-wrap items-center justify-between gap-x-16 gap-y-7 py-14 md:py-16">
          <div className="grid max-w-xl gap-3">
            <h2 className={title}>{t("ctaHeading")}</h2>
            <p className="text-lg">{t("ctaBody")}</p>
          </div>
          <Link href="/register" className={buttonVariants({ variant: "dark" })}>
            {t("cta")}
          </Link>
        </div>
      </section>
    </>
  );
}
