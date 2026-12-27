import { useLocale, useTranslations } from "next-intl";
import Image from "next/image";
import { type ReactNode, Suspense } from "react";
import { LanguageSwitch } from "@/components/language-switch";
import { SiteShell } from "@/components/site-shell";
import { buttonVariants } from "@/components/ui/button";
import { isAvailable, isChecked, languageOf, LOCALES } from "@/lib/languages";
import { Link } from "@/lib/navigation";
import { cn } from "@/lib/utils";

const MENU = [
  { href: "/services", text: "find" },
  { href: "/#business", text: "business" },
  { href: "/pricing", text: "pricing" },
] as const;

const LEGAL = ["privacy", "terms", "contact"] as const;

/** Header, languages and footer of the public pages. */
export function PublicShell({ wide, children }: { wide?: boolean; children: ReactNode }) {
  const t = useTranslations();
  const draft = !isChecked(languageOf(useLocale()));
  const choice = LOCALES.filter(isAvailable).length > 1;
  return (
    <SiteShell
      wide={wide}
      action={
        <nav aria-label={t("Nav.main")} className="flex items-center gap-6 font-semibold">
          {/* On a phone these are in the footer, so the page itself starts sooner. */}
          {MENU.map(({ href, text }) => (
            <Link
              key={href}
              href={href}
              className="hidden min-h-11 items-center hover:text-primary lg:inline-flex"
            >
              {t(`Nav.${text}`)}
            </Link>
          ))}
          <Link href="/login" className="inline-flex min-h-11 items-center hover:text-primary">
            {t("Nav.login")}
          </Link>
          <Link href="/register" className={cn(buttonVariants(), "hidden sm:inline-flex")}>
            {t("Home.cta")}
          </Link>
        </nav>
      }
      below={
        (choice || draft) && (
          <div className="border-b bg-muted print:hidden">
            <div className="container-page">
              {/* The links need the address, which is not always known beforehand. */}
              <Suspense fallback={<div className="min-h-11" />}>
                <LanguageSwitch />
              </Suspense>
              {draft && <p className="pb-3 text-sm font-semibold">{t("Languages.draft")}</p>}
            </div>
          </div>
        )
      }
      footer={
        // A business page keeps its buttons at the bottom of a phone's screen: leave room for them.
        <footer className="bg-foreground py-12 text-background max-md:in-[body:has(.page-actions)]:pb-32 [--ring:var(--background)] print:hidden">
          <div className="container-page flex flex-wrap items-end justify-between gap-x-16 gap-y-6">
            <div className="grid gap-4">
              <Image
                src="/khangela-logo-white.svg"
                alt="Khangela"
                width={181}
                height={40}
                unoptimized
              />
              <p>{t("Footer.about")}</p>
            </div>
            <nav aria-label={t("Footer.label")} className="flex flex-wrap gap-x-6">
              {[...MENU, { href: "/register", text: "register" } as const].map(({ href, text }) => (
                <Link
                  key={href}
                  href={href}
                  className="inline-flex min-h-11 items-center underline"
                >
                  {text === "register" ? t("Home.cta") : t(`Nav.${text}`)}
                </Link>
              ))}
              {LEGAL.map((page) => (
                <Link
                  key={page}
                  href={`/${page}`}
                  className="inline-flex min-h-11 items-center underline"
                >
                  {t(`Legal.${page}`)}
                </Link>
              ))}
            </nav>
          </div>
        </footer>
      }
    >
      {children}
    </SiteShell>
  );
}
