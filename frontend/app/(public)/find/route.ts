import { findPlace } from "@/lib/api/server";

/** Turns the search form into a clean, shareable address such as /plumbers/gqeberha. */
export async function GET(request: Request) {
  const query = new URL(request.url).searchParams;
  const trade = query.get("trade") ?? "";
  const text = (query.get("place") ?? "").trim().slice(0, 80);
  const place = text.length >= 2 ? await findPlace(text) : undefined;
  // The target is built from checked values only, so this cannot redirect to another site.
  const ok = place && /^[a-z0-9-]+$/.test(trade);
  return new Response(null, {
    status: 303,
    headers: { Location: ok ? `/${trade}/${place.slug}` : "/place-not-found" },
  });
}
