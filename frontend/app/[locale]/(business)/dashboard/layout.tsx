import type { Metadata } from "next";
import type { ReactNode } from "react";
import { LogoutButton } from "@/components/logout-button";
import { SiteShell } from "@/components/site-shell";

export const metadata: Metadata = { robots: { index: false, follow: false } };

export default function PrivateLayout({ children }: { children: ReactNode }) {
  return <SiteShell action={<LogoutButton />}>{children}</SiteShell>;
}
