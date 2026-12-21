import { useTranslations } from "next-intl";
import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";
import { formatMonth, monthParam, shiftMonth } from "@/lib/month";
import { cn } from "@/lib/utils";

/** The month as a heading, with links to the months around it. */
export function MonthNav({ path, month }: { path: string; month: string }) {
  const t = useTranslations("Months");
  return (
    <div className="grid gap-3">
      <h2 className="text-2xl">{formatMonth(month)}</h2>
      <div className="flex flex-wrap gap-2">
        {([-1, 1] as const).map((by) => (
          <Link
            key={by}
            href={`${path}?month=${monthParam(shiftMonth(month, by))}`}
            className={cn(buttonVariants({ variant: "outline" }))}
          >
            {t(by < 0 ? "previous" : "next")}
          </Link>
        ))}
      </div>
    </div>
  );
}
