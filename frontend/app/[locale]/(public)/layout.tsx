import { useLocale, useTranslations } from "next-intl";
import { Suspense } from "react";
import { LanguageSwitch } from "@/components/language-switch";
import { SiteShell } from "@/components/site-shell";
import { buttonVariants } from "@/components/ui/button";
import { isAvailable, isChecked, languageOf, LOCALES } from "@/lib/languages";
import { Link } from "@/lib/navigation";
import { cn } from "@/lib/utils";

export default function PublicLayout({ children }: LayoutProps<"/[locale]">) {
  const t = useTranslations();
  const draft = !isChecked(languageOf(useLocale()));
  const choice = LOCALES.filter(isAvailable).length > 1;
  return (
    <SiteShell
      action={
        <Link href="/login" className={cn(buttonVariants({ variant: "outline" }))}>
          {t("Nav.login")}
        </Link>
      }
      below={
        (choice || draft) && (
          <div className="border-b bg-muted print:hidden">
            <div className="mx-auto max-w-5xl px-4">
              {/* The links need the address, which is not always known beforehand. */}
              <Suspense fallback={<div className="min-h-11" />}>
                <LanguageSwitch />
              </Suspense>
              {draft && <p className="pb-3 text-sm font-semibold">{t("Languages.draft")}</p>}
            </div>
          </div>
        )
      }
    >
      {children}
    </SiteShell>
  );
}
