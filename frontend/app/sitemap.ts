import type { MetadataRoute } from "next";
import { connection } from "next/server";
import { getSitemap } from "@/lib/api/server";
import { siteUrl } from "@/lib/site";

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  await connection();
  const { businesses, pages } = await getSitemap();
  return [
    { url: siteUrl() },
    { url: `${siteUrl()}/pricing` },
    ...pages.map(({ trade, place }) => ({ url: `${siteUrl()}/${trade}/${place}` })),
    ...businesses.map(({ slug, updated_at }) => ({
      url: `${siteUrl()}/b/${slug}`,
      lastModified: updated_at,
    })),
  ];
}
