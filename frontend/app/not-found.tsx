import { useTranslations } from "next-intl";
import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";

export default function NotFound() {
  const t = useTranslations("Error");
  return (
    <main className="mx-auto grid max-w-md justify-items-start gap-6 px-4 py-12">
      <h1 className="text-3xl">{t("notFound")}</h1>
      <Link href="/" className={buttonVariants()}>
        {t("home")}
      </Link>
    </main>
  );
}
