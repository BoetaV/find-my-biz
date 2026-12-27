import type { MetadataRoute } from "next";
import { connection } from "next/server";
import { getSitemap } from "@/lib/api/server";
import { LEGAL_REVIEWED } from "@/lib/company";
import { isChecked, type Language, LOCALES, pathIn } from "@/lib/languages";
import { siteUrl } from "@/lib/site";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  await connection();
  const { businesses, pages } = await getSitemap();
  const url = (language: Language, path: string) =>
    siteUrl() + (path === "/" && language === "en" ? "" : pathIn(language, path));
  return LOCALES.filter(isChecked).flatMap((language) => [
    { url: url(language, "/") },
    { url: url(language, "/services") },
    { url: url(language, "/pricing") },
    ...(LEGAL_REVIEWED ? ["/privacy", "/terms", "/contact"] : []).map((path) => ({
      url: url(language, path),
    })),
    ...pages.map(({ trade, place }) => ({ url: url(language, `/${trade}/${place}`) })),
    ...businesses.map(({ slug, updated_at }) => ({
      url: url(language, `/b/${slug}`),
      lastModified: updated_at,
    })),
  ]);
}
