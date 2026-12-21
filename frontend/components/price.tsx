import { useTranslations } from "next-intl";
import type { components } from "@/lib/api/schema";
import { formatRand } from "@/lib/format";

type Service = components["schemas"]["ServiceOut"];

export function Price({ price_type, price_cents }: Pick<Service, "price_type" | "price_cents">) {
  const t = useTranslations("Profile");
  if (price_cents === null) return t("quote");
  const amount = formatRand(price_cents);
  return price_type === "from" ? t("from", { price: amount }) : amount;
}

export function CalloutFee({ callout_fee_cents }: Pick<Service, "callout_fee_cents">) {
  const t = useTranslations("Profile");
  return callout_fee_cents ? t("callout", { price: formatRand(callout_fee_cents) }) : null;
}
