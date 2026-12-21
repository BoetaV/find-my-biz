import "server-only";
import { cacheLife } from "next/cache";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

type Role = components["schemas"]["Role"];

const baseUrl = process.env.API_URL ?? "http://localhost:8100";

export async function getTrades() {
  "use cache";
  cacheLife("hours");
  const { data } = await createClient<paths>({ baseUrl }).GET("/api/v1/trades");
  // Throwing keeps a failed response out of the cache.
  if (!data) throw new Error("Trades request failed");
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
