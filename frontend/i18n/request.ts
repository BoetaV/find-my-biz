import { getRequestConfig } from "next-intl/server";
import { locale as addressLocale } from "next/root-params";
import { isLanguage, languageOf, LANGUAGES } from "@/lib/languages";
import af from "../messages/af.json";
import en from "../messages/en.json";
import xh from "../messages/xh.json";

type Texts = { [key: string]: string | Texts };

/** English fills in what is not translated, such as the dashboard. */
function fill(base: Texts, changes: Texts): Texts {
  const result = { ...base };
  for (const [key, value] of Object.entries(changes)) {
    const old = result[key];
    result[key] = typeof value === "object" && typeof old === "object" ? fill(old, value) : value;
  }
  return result;
}

const messages = { en, xh: fill(en, xh) as typeof en, af: fill(en, af) as typeof en };

export default getRequestConfig(async ({ locale }) => {
  // A route handler passes the language itself. Pages have it in their address.
  const wanted = locale ? languageOf(locale) : await addressLocale();
  const language = isLanguage(wanted) ? wanted : "en";
  return {
    locale: LANGUAGES[language].tag,
    timeZone: "Africa/Johannesburg",
    messages: messages[language],
  };
});
