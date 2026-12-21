import { useTranslations } from "next-intl";
import type { components } from "@/lib/api/schema";

/** Always says what was checked, never just "Verified". */
export function VerifiedBadge({ type }: { type: components["schemas"]["RegistrationType"] }) {
  const t = useTranslations("Registration");
  return (
    <span className="rounded-sm border border-primary px-2 py-0.5 text-sm font-medium text-primary">
      {t("badge", { name: t(type) })}
    </span>
  );
}
