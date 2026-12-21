import { useTranslations } from "next-intl";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { Link } from "@/lib/navigation";

type Props = { name: string; slug: string; className?: string };

export function BookButton({ name, slug, className }: Props) {
  const t = useTranslations("Profile");
  return (
    <Link
      href={`/b/${slug}/book`}
      aria-label={t("bookLabel", { name })}
      rel="nofollow"
      prefetch={false}
      className={cn(buttonVariants({ variant: "highlight" }), className)}
    >
      {t("book")}
    </Link>
  );
}
