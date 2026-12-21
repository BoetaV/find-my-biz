import { useTranslations } from "next-intl";
import type { components } from "@/lib/api/schema";
import { formatRand } from "@/lib/format";

type Service = components["schemas"]["ServiceOut"];

export function ServiceList({ services }: { services: Service[] }) {
  const t = useTranslations("Profile");
  const price = ({ price_type, price_cents }: Service) => {
    if (price_cents === null) return t("quote");
    const amount = formatRand(price_cents);
    return price_type === "from" ? t("from", { price: amount }) : amount;
  };
  return (
    <ul className="divide-y rounded-xl border">
      {services.map((service) => (
        <li key={service.id} className="flex flex-wrap justify-between gap-x-6 gap-y-1 p-4">
          <span className="min-w-0 break-words">{service.name}</span>
          <span className="font-semibold">{price(service)}</span>
          {!!service.callout_fee_cents && (
            <span className="w-full text-sm text-muted-foreground">
              {t("callout", { price: formatRand(service.callout_fee_cents) })}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}
