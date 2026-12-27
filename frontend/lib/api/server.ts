import "server-only";
import { cacheLife } from "next/cache";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import createClient from "openapi-fetch";
import { cache } from "react";
import type { components, paths } from "./schema";

type Role = components["schemas"]["Role"];

const baseUrl = process.env.API_URL ?? "http://localhost:8100";

export const publicApi = () => createClient<paths>({ baseUrl });

/** What the API needs to count a real visitor once and to spot robots. */
export function passOn(from: Headers) {
  const headers: Record<string, string> = {};
  for (const name of ["cookie", "user-agent", "x-forwarded-for"]) {
    const value = from.get(name);
    if (value) headers[name] = value;
  }
  return headers;
}

/** Trades and places for the search form. They rarely change, so they are cached. */
export async function getSearchOptions() {
  "use cache";
  cacheLife("hours");
  const [trades, places] = await Promise.all([
    publicApi().GET("/api/v1/trades"),
    publicApi().GET("/api/v1/places/all"),
  ]);
  // Throwing keeps a failed response out of the cache.
  if (!trades.data || !places.data) throw new Error("Search options request failed");
  return { categories: trades.data, places: places.data };
}

/** Prices for everyone. They live in the API, so they are written down once. */
export async function getPlans() {
  "use cache";
  cacheLife("minutes");
  const { data } = await publicApi().GET("/api/v1/plans");
  if (!data) throw new Error("Plans request failed");
  return data;
}

export const PAGE_SIZE = 20;

/** Null when the trade, place or service does not exist. Shared by a page and its metadata. */
export const searchBusinesses = cache(
  async (trade: string, place: string, service: string | undefined, page: number) => {
    const { data, response } = await publicApi().GET("/api/v1/search", {
      params: {
        query: { trade, place, service, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE },
      },
      cache: "no-store",
    });
    if (!data && response.status !== 404) throw new Error("Search request failed");
    return data ?? null;
  },
);

export const getBusiness = cache(async (slug: string) => {
  const { data, response } = await publicApi().GET("/api/v1/businesses/{slug}", {
    params: { path: { slug } },
    cache: "no-store",
  });
  if (!data && response.status !== 404) throw new Error("Business request failed");
  return data ?? null;
});

/** A customer's booking, by the private token in their link. Null when there is none. */
export async function lookUpBooking(token: string) {
  const { data, response } = await publicApi().POST("/api/v1/bookings/lookup", {
    body: { token },
    cache: "no-store",
  });
  if (!data && response.status !== 404 && response.status !== 422) {
    throw new Error("Booking request failed");
  }
  return data ?? null;
}

/** The trades with businesses in one town or suburb. Null for a place we do not know. */
export async function getTradesIn(place: string) {
  const { data, response } = await publicApi().GET("/api/v1/places/{slug}/trades", {
    params: { path: { slug: place } },
    cache: "no-store",
  });
  if (response.status === 404) return null;
  if (!data) throw new Error("Trades request failed");
  return data;
}

export async function findPlace(q: string, province?: string) {
  const { data } = await publicApi().GET("/api/v1/places", {
    params: { query: { q, limit: 1, province } },
    cache: "no-store",
  });
  return data?.[0];
}

export async function getSitemap() {
  const { data } = await publicApi().GET("/api/v1/sitemap", { cache: "no-store" });
  if (!data) throw new Error("Sitemap request failed");
  return data;
}

/** API client that carries the visitor's session. */
export async function sessionApi() {
  return createClient<paths>({ baseUrl, headers: { cookie: (await cookies()).toString() } });
}

/** Send people without this role elsewhere. The API enforces the same rule on its own. */
export async function requireRole(role: Role) {
  const { data: user, response } = await (await sessionApi()).GET("/api/v1/auth/me");
  if (response.status === 401) redirect("/login");
  if (!user) throw new Error("Session request failed");
  if (user.role !== role) {
    redirect({ admin: "/admin", owner: "/dashboard", customer: "/" }[user.role]);
  }
  return user;
}

/** The signed-in owner's business, or null if they have not added one. */
export async function getOwnBusiness() {
  const { data, response } = await (await sessionApi()).GET("/api/v1/owner/business");
  if (!data && response.status !== 404) throw new Error("Business request failed");
  return data ?? null;
}

/** Everything the owner's dashboard shows about bookings, leads and results. */
export async function getOverview() {
  const client = await sessionApi();
  const [summary, results, ads] = await Promise.all([
    client.GET("/api/v1/owner/bookings/summary"),
    client.GET("/api/v1/owner/results"),
    client.GET("/api/v1/owner/campaigns"),
  ]);
  if (!summary.data || !results.data || !ads.data) throw new Error("Overview request failed");
  return {
    summary: summary.data,
    results: results.data,
    adsWaiting: ads.data.filter(({ state }) => state === "sent").length,
  };
}
