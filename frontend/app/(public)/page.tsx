import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { buttonVariants } from "@/components/ui/button";
import { getTrades } from "@/lib/api/server";

async function Trades() {
  // The API is not running while the site is being built, so load this on request.
  await connection();
  const t = await getTranslations("Home");
  const categories = await getTrades().catch(() => null);
  if (!categories) return <p role="alert">{t("error")}</p>;
  return (
    <div className="grid gap-x-10 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
      {categories.map((category) => (
        <section key={category.slug} className="border-t-2 border-highlight pt-3">
          <h3 className="mb-2 font-heading text-lg font-bold">{category.name}</h3>
          <p className="leading-relaxed text-muted-foreground">
            {category.trades.map((trade) => trade.name).join(", ")}
          </p>
        </section>
      ))}
    </div>
  );
}

export default function HomePage() {
  const t = useTranslations("Home");
  return (
    <div className="grid gap-12 md:gap-16">
      <section className="grid max-w-2xl justify-items-start gap-5">
        <h1 className="text-4xl leading-tight md:text-5xl">{t("heading")}</h1>
        <p className="text-lg text-muted-foreground">{t("intro")}</p>
        <Link href="/register" className={buttonVariants()}>
          {t("cta")}
        </Link>
      </section>
      <section className="grid content-start gap-6">
        <h2 className="text-2xl">{t("tradesHeading")}</h2>
        <Suspense fallback={<p>{t("loading")}</p>}>
          <Trades />
        </Suspense>
      </section>
    </div>
  );
}
