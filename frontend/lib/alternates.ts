import type { Metadata } from "next";
import { isChecked, type Language, LANGUAGES, LOCALES, pathIn } from "@/lib/languages";

/** The page's own address, and the same page in the other languages that are live. */
export function alternates(language: Language, path: string): Metadata["alternates"] {
  const live = LOCALES.filter(isChecked);
  return {
    canonical: pathIn(language, path),
    languages:
      live.length > 1
        ? {
            ...Object.fromEntries(live.map((item) => [LANGUAGES[item].tag, pathIn(item, path)])),
            "x-default": path,
          }
        : undefined,
  };
}
