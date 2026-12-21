import { useTranslations } from "next-intl";
import type { components } from "@/lib/api/schema";
import { formatRand } from "@/lib/format";

/** Where the ad money is: paid in, spent, kept for ads and free. */
export function AdBalance({ money }: { money: components["schemas"]["AdBalance"] }) {
  const t = useTranslations("AdMoney");
  return (
    <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
      {(["available", "held", "spent", "paid_in"] as const).map((key) => (
        <div key={key} className="flex flex-col-reverse justify-end">
          <dt className="text-sm text-muted-foreground">{t(key)}</dt>
          <dd className="text-xl font-bold">{formatRand(money[`${key}_cents`])}</dd>
        </div>
      ))}
    </dl>
  );
}
