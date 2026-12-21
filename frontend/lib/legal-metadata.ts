import type { Metadata } from "next";
import { getLocale, getTranslations } from "next-intl/server";
import { alternates } from "@/lib/alternates";
import { LEGAL_REVIEWED } from "@/lib/company";
import { languageOf } from "@/lib/languages";

/** Search engines skip these pages while they are drafts. */
export async function legalMetadata(page: "privacy" | "terms" | "contact"): Promise<Metadata> {
  const t = await getTranslations("Legal");
  return {
    title: t(page),
    robots: LEGAL_REVIEWED ? undefined : { index: false, follow: true },
    alternates: alternates(languageOf(await getLocale()), `/${page}`),
  };
}
