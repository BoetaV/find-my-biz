import { useTranslations } from "next-intl";
import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type Props = { name: string; slug: string; className?: string };

export function BookButton({ name, slug, className }: Props) {
  const t = useTranslations("Profile");
  return (
    <Link
      href={`/b/${slug}/book`}
      aria-label={t("bookLabel", { name })}
      rel="nofollow"
      prefetch={false}
      className={cn(buttonVariants(), className)}
    >
      {t("book")}
    </Link>
  );
}
