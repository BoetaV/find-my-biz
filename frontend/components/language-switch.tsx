"use client";

import { useLocale, useTranslations } from "next-intl";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import { languageOf, isAvailable, LANGUAGES, LOCALES, pathIn, splitPath } from "@/lib/languages";

/** Shown only when there is something to choose. Each language is written in its own words. */
export function LanguageSwitch() {
  const t = useTranslations("Languages");
  const current = languageOf(useLocale());
  // The server sees the inner address, with /en. The browser does not. Both give the same rest.
  const { rest } = splitPath(usePathname());
  return (
    <nav aria-label={t("label")} className="flex flex-wrap gap-x-5">
      {LOCALES.filter(isAvailable).map((language) => (
        // A full page load, because the whole page changes language.
        <a
          key={language}
          href={pathIn(language, rest)}
          lang={LANGUAGES[language].tag}
          hrefLang={LANGUAGES[language].tag}
          aria-current={language === current ? "true" : undefined}
          className={cn(
            "inline-flex min-h-11 items-center text-sm",
            language === current ? "font-semibold" : "text-primary underline",
          )}
        >
          {LANGUAGES[language].name}
        </a>
      ))}
    </nav>
  );
}
