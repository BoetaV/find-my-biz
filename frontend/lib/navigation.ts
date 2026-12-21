import { createNavigation } from "next-intl/navigation";
import { LANGUAGES } from "@/lib/languages";

const { en, xh, af } = LANGUAGES;

/**
 * Links for public pages: they stay in the reader's language. The dashboard and admin pages are
 * in English only, so links to them use next/link.
 */
export const { Link, useRouter } = createNavigation({
  locales: [en.tag, xh.tag, af.tag],
  defaultLocale: en.tag,
  localePrefix: { mode: "as-needed", prefixes: { [xh.tag]: "/xh", [af.tag]: "/af" } },
  localeCookie: false,
  localeDetection: false,
});
