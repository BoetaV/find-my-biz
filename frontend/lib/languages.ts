/**
 * The languages of the public pages. Texts are in messages/, trade names in messages/trades.json.
 *
 * A language is live only when `checked` is true. Set it after a fluent speaker has read every
 * text (see docs/translations.md). Until then it shows only where PREVIEW_LANGUAGES is on, marked
 * as a draft and hidden from search engines.
 */
export const LANGUAGES = {
  en: { name: "English", tag: "en-ZA", openGraph: "en_ZA", checked: true },
  xh: { name: "isiXhosa", tag: "xh-ZA", openGraph: "xh_ZA", checked: false },
  af: { name: "Afrikaans", tag: "af-ZA", openGraph: "af_ZA", checked: false },
} as const;

export type Language = keyof typeof LANGUAGES;
export const LOCALES = Object.keys(LANGUAGES) as Language[];

/**
 * What next-intl calls the locale. It decides how numbers look, so it needs the country: "1 200"
 * in en-ZA is "1,200" in en. Everything else uses the short code.
 */
export type Tag = (typeof LANGUAGES)[Language]["tag"];

export const languageOf = (tag: Tag): Language =>
  LOCALES.find((language) => LANGUAGES[language].tag === tag) ?? "en";

export const isLanguage = (value: unknown): value is Language =>
  typeof value === "string" && Object.hasOwn(LANGUAGES, value);

export const isChecked = (language: Language): boolean => LANGUAGES[language].checked;

/** next.config.ts fixes this into the build. */
export const isAvailable = (language: Language) =>
  isChecked(language) || process.env.PREVIEW_LANGUAGES === "true";

/** "/xh/pricing" to xh and "/pricing". English has no prefix. */
export function splitPath(path: string): { language: Language | null; rest: string } {
  const [, first = "", ...others] = path.split("/");
  if (!isLanguage(first)) return { language: null, rest: path };
  return { language: first, rest: `/${others.join("/")}` };
}

export function pathIn(language: Language, path: string) {
  if (language === "en") return path;
  return path === "/" ? `/${language}` : `/${language}${path}`;
}
