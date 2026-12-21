import { PublicShell } from "@/components/public-shell";

/** The home page has bands of colour from edge to edge. */
export default function HomeLayout({ children }: LayoutProps<"/[locale]">) {
  return <PublicShell wide>{children}</PublicShell>;
}
