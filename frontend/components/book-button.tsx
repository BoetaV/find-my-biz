import { useTranslations } from "next-intl";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { Link } from "@/lib/navigation";

type Props = {
  name: string;
  slug: string;
  /** Opens the booking with this service already chosen. */
  service?: string;
  className?: string;
};

export function BookButton({ name, slug, service, className }: Props) {
  const t = useTranslations("Profile");
  return (
    <Link
      href={`/b/${slug}/book${service ? `?service=${service}` : ""}`}
      aria-label={t("bookLabel", { name })}
      rel="nofollow"
      prefetch={false}
      className={cn(buttonVariants({ variant: "highlight" }), className)}
    >
      {t("book")}
    </Link>
  );
}
