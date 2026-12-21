import { useTranslations } from "next-intl";
import type { components } from "@/lib/api/schema";
import { WEEKDAYS } from "@/lib/weekdays";

export function HoursTable({ hours }: { hours: components["schemas"]["HoursOut"][] }) {
  const t = useTranslations();
  return (
    <dl className="grid max-w-sm grid-cols-2 gap-y-1">
      {WEEKDAYS.map((day, weekday) => {
        const rule = hours.find((item) => item.weekday === weekday);
        return (
          <div key={day} className="contents">
            <dt>{t(`Days.${day}`)}</dt>
            <dd>
              {rule
                ? `${rule.opens.slice(0, 5)} – ${rule.closes.slice(0, 5)}`
                : t("Profile.closed")}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}
