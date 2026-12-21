import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { DemoBadge } from "@/components/demo-badge";
import type { components } from "@/lib/api/schema";

type Business = components["schemas"]["BusinessListItem"];

export function BusinessSummary({ business, action }: { business: Business; action?: ReactNode }) {
  const t = useTranslations();
  return (
    <article className="grid content-start gap-3 rounded-lg border p-4">
      <div className="flex flex-wrap items-center gap-2">
        <h2 className="min-w-0 text-lg break-words">{business.name}</h2>
        {business.is_demo && <DemoBadge />}
        <span className="rounded-sm bg-secondary px-2 py-0.5 text-sm">
          {t(`Status.${business.status}`)}
        </span>
      </div>
      <dl className="grid gap-1 text-muted-foreground">
        <div className="flex flex-wrap gap-x-2">
          <dt>{t("Dashboard.trades")}:</dt>
          <dd className="text-foreground">
            {business.trades.map((x) => x.name).join(", ") || "–"}
          </dd>
        </div>
        {business.second_trade && business.second_trade_status && (
          <div className="flex flex-wrap gap-x-2">
            <dt>{t("Dashboard.secondTrade")}:</dt>
            <dd className="text-foreground">
              {t(`Dashboard.secondTradeStatus.${business.second_trade_status}`, {
                trade: business.second_trade.name,
              })}
            </dd>
          </div>
        )}
        <div className="flex flex-wrap gap-x-2">
          <dt>{t("Dashboard.areas")}:</dt>
          <dd className="text-foreground">{business.areas.map((x) => x.name).join(", ") || "–"}</dd>
        </div>
      </dl>
      {action}
    </article>
  );
}
