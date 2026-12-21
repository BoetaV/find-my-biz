import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { connection } from "next/server";
import { SearchForm } from "@/components/search-form";
import { getSearchOptions } from "@/lib/api/server";

export const instant = false;

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Search");
  return { title: t("notFoundHeading"), robots: { index: false } };
}

export default async function PlaceNotFoundPage() {
  await connection();
  const t = await getTranslations("Search");
  return (
    <div className="grid gap-6">
      <h1 className="text-3xl">{t("notFoundHeading")}</h1>
      <p>{t("notFoundBody")}</p>
      <SearchForm {...await getSearchOptions()} />
    </div>
  );
}
