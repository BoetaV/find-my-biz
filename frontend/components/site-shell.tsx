import { useTranslations } from "next-intl";
import Image from "next/image";
import type { ReactNode } from "react";
import { Link } from "@/lib/navigation";

type Props = {
  action: ReactNode;
  below?: ReactNode;
  footer?: ReactNode;
  /** The page sets its own margins. */
  wide?: boolean;
  children: ReactNode;
};

export function SiteShell({ action, below, footer, wide, children }: Props) {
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
        <div className="container-page flex min-h-16 items-center justify-between gap-4 md:min-h-20">
          <Link href="/" aria-label={t("home")} className="flex min-h-11 items-center">
            <Image
              src="/khangela-logo.svg"
              alt=""
              width={181}
              height={40}
              className="h-8 w-auto md:h-10"
              loading="eager"
              unoptimized
            />
          </Link>
          {action}
        </div>
      </header>
      {below}
      <main id="content" className={
          wide
            ? "flex-1"
            : // A page marked .page-wide sets its own margins.
              "container-page flex-1 py-8 has-[>.page-wide]:max-w-none has-[>.page-wide]:p-0 md:py-12"
        }>
        {children}
      </main>
      {footer}
    </>
  );
}
