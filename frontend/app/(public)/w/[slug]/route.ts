import { getTranslations } from "next-intl/server";
import { passOn, publicApi } from "@/lib/api/server";
import { whatsappLink } from "@/lib/format";

/** The tracked WhatsApp link for ads and buttons: count the tap, then open the chat. */
export async function GET(request: Request, { params }: RouteContext<"/w/[slug]">) {
  const { slug } = await params;
  const code = new URL(request.url).searchParams.get("c")?.slice(0, 40);
  const headers = new Headers({ "Cache-Control": "no-store", "X-Robots-Tag": "noindex" });
  // Without a number, the profile page explains what is going on.
  headers.set("Location", `/b/${encodeURIComponent(slug)}`);
  try {
    const { data, response } = await publicApi().POST("/api/v1/businesses/{slug}/clicks", {
      params: { path: { slug } },
      body: { type: "whatsapp", code },
      headers: passOn(request.headers),
      cache: "no-store",
    });
    if (data?.whatsapp_phone) {
      const t = await getTranslations("Profile");
      const message = data.campaign_code
        ? t("messageRef", { name: data.name, code: data.campaign_code })
        : t("message", { name: data.name });
      // The number comes from our database, never from the address.
      headers.set("Location", whatsappLink(data.whatsapp_phone, message));
    }
    for (const cookie of response.headers.getSetCookie()) headers.append("Set-Cookie", cookie);
  } catch {
    // The API is down: the profile page shows a friendly error.
  }
  return new Response(null, { status: 302, headers });
}
