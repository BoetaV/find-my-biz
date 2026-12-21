import { useTranslations } from "next-intl";

export function DemoBadge() {
  const t = useTranslations("Status");
  return (
    <span className="rounded-sm bg-foreground px-2 py-0.5 text-sm text-background">{t("demo")}</span>
  );
}
