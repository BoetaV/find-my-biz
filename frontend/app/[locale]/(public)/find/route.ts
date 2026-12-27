import { findPlace, passOn, publicApi } from "@/lib/api/server";
import { isLanguage, pathIn } from "@/lib/languages";

/** Turns the search form into a clean, shareable address such as /plumbers/gqeberha. */
export async function GET(request: Request, { params }: RouteContext<"/[locale]/find">) {
  const { locale } = await params;
  const language = isLanguage(locale) ? locale : "en";
  const query = new URL(request.url).searchParams;
  const trade = query.get("trade") ?? "";
  const text = (query.get("place") ?? "").trim().slice(0, 80);
  const asked = query.get("province") ?? "";
  // Only a town in the chosen province. An old link without one still searches everywhere.
  const province = /^[a-z0-9-]{1,120}$/.test(asked) ? asked : undefined;
  const place = text.length >= 2 ? await findPlace(text, province) : undefined;
  // The target is built from checked values only, so this cannot redirect to another site.
  const ok = place && /^[a-z0-9-]+$/.test(trade);
  if (ok) {
    // Searches that find nobody show us which businesses to look for next.
    await publicApi()
      .POST("/api/v1/searches", {
        body: { trade, place: place.slug },
        headers: passOn(request.headers),
      })
      .catch(() => undefined);
  }
  return new Response(null, {
    status: 303,
    headers: { Location: pathIn(language, ok ? `/${trade}/${place.slug}` : "/place-not-found") },
  });
}
