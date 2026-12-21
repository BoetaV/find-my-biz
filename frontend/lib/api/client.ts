import createClient from "openapi-fetch";
import type { paths } from "./schema";

/** For client components. Requests go to our own origin and are proxied to the API. */
export const api = createClient<paths>({ baseUrl: "/" });
