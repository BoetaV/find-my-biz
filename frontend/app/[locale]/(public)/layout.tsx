import { PublicShell } from "@/components/public-shell";

export default function PublicLayout({ children }: LayoutProps<"/[locale]">) {
  return <PublicShell>{children}</PublicShell>;
}
