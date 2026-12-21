import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { type ReactNode, Suspense } from "react";
import { LogoutButton } from "@/components/logout-button";
import { SectionNav } from "@/components/section-nav";
import { SiteShell } from "@/components/site-shell";

export const metadata: Metadata = { robots: { index: false, follow: false } };

export default function PrivateLayout({ children }: { children: ReactNode }) {
  const t = useTranslations("AdminNav");
  return (
    <SiteShell action={<LogoutButton />}>
      {/* The menu needs the address, which is not known until the request. */}
      <Suspense fallback={<div className="mb-8 min-h-15" />}>
        <SectionNav
          label={t("label")}
          items={[
            { href: "/admin", text: t("businesses") },
            { href: "/admin/campaigns", text: t("campaigns") },
            { href: "/admin/calendar", text: t("calendar") },
            { href: "/admin/reports", text: t("reports") },
            { href: "/admin/billing", text: t("billing") },
            { href: "/admin/reviews", text: t("reviews") },
            { href: "/admin/prospects", text: t("prospects") },
            { href: "/admin/overview", text: t("overview") },
          ]}
        />
      </Suspense>
      {children}
    </SiteShell>
  );
}
