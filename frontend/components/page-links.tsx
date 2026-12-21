import { useTranslations } from "next-intl";
import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type Props = { page: number; more: boolean; link: (page: number) => string };

export function PageLinks({ page, more, link }: Props) {
  const t = useTranslations("Results");
  const style = cn(buttonVariants({ variant: "outline" }));
  return (
    <div className="flex flex-wrap gap-2 empty:hidden">
      {page > 1 && (
        <Link href={link(page - 1)} className={style}>
          {t("previous")}
        </Link>
      )}
      {more && (
        <Link href={link(page + 1)} className={style}>
          {t("next")}
        </Link>
      )}
    </div>
  );
}
