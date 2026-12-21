import { useTranslations } from "next-intl";
import Image from "next/image";
import Link from "next/link";
import type { ReactNode } from "react";

export function SiteShell({ action, children }: { action: ReactNode; children: ReactNode }) {
  const t = useTranslations("Nav");
  return (
    <>
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:absolute focus:z-10 focus:m-2 focus:rounded-lg focus:bg-background focus:p-3"
      >
        {t("skip")}
      </a>
      <header className="border-b print:hidden">
        <div className="mx-auto flex min-h-16 max-w-5xl items-center justify-between gap-4 px-4">
          <Link href="/" aria-label={t("home")} className="flex min-h-11 items-center">
            <Image
              src="/khangela-logo.svg"
              alt=""
              width={145}
              height={32}
              loading="eager"
              unoptimized
            />
          </Link>
          {action}
        </div>
      </header>
      <main id="content" className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 md:py-12">
        {children}
      </main>
    </>
  );
}
