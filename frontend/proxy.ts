import { type NextRequest, NextResponse } from "next/server";
import { isAvailable, isChecked, pathIn, splitPath } from "@/lib/languages";

/** The dashboard and admin pages are in English only. */
const ENGLISH_ONLY = /^\/(dashboard|admin)(\/|$)/;

/**
 * Pages live in app/[locale]. English addresses have no prefix, so existing links keep working:
 * "/pricing" shows app/en/pricing, and "/xh/pricing" is isiXhosa.
 */
export function proxy(request: NextRequest) {
  const response = route(request);
  // The temporary address of a demo (see docs/demo.md) must never show up in a search engine.
  if (request.headers.get("host")?.endsWith(".trycloudflare.com")) {
    response.headers.set("X-Robots-Tag", "noindex, nofollow");
  }
  return response;
}

function route(request: NextRequest) {
  const url = request.nextUrl.clone();
  const { language, rest } = splitPath(url.pathname);
  if (language === null) {
    url.pathname = `/en${url.pathname === "/" ? "" : url.pathname}`;
    return NextResponse.rewrite(url);
  }
  if (language === "en" || !isAvailable(language) || ENGLISH_ONLY.test(rest)) {
    url.pathname = pathIn("en", rest);
    return NextResponse.redirect(url);
  }
  const response = NextResponse.next();
  if (!isChecked(language)) response.headers.set("X-Robots-Tag", "noindex, nofollow");
  return response;
}

export const config = {
  // Everything except the API, WhatsApp links, and files such as pictures and the sitemap.
  matcher: ["/((?!api/|_next/|w/|opengraph-image|.*\\.).*)"],
};
