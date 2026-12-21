import type { MetadataRoute } from "next";
import { LOCALES, pathIn } from "@/lib/languages";
import { siteUrl } from "@/lib/site";

const PRIVATE = LOCALES.flatMap((language) => [
  pathIn(language, "/find"),
  pathIn(language, "/booking"),
]);

export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", disallow: ["/dashboard", "/admin", "/w/", ...PRIVATE] },
    sitemap: `${siteUrl()}/sitemap.xml`,
  };
}
