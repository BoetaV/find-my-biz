import { useTranslations } from "next-intl";
import Link from "next/link";
import { SiteShell } from "@/components/site-shell";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export default function PublicLayout({ children }: LayoutProps<"/">) {
  const t = useTranslations("Nav");
  return (
    <SiteShell
      action={
        <Link href="/login" className={cn(buttonVariants({ variant: "outline" }))}>
          {t("login")}
        </Link>
      }
    >
      {children}
    </SiteShell>
  );
}
