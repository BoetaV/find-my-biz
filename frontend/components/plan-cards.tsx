import { useTranslations } from "next-intl";
import { buttonVariants } from "@/components/ui/button";
import type { components } from "@/lib/api/schema";
import { formatRand } from "@/lib/format";
import { Link } from "@/lib/navigation";
import { cn } from "@/lib/utils";

type Name = components["schemas"]["PlanOut"]["plan"] | "free";
type Props = { plans: components["schemas"]["PlanOut"][]; heading: "h2" | "h3" };

export function PlanCards({ plans, heading: Heading }: Props) {
  const t = useTranslations("Plans");
  const card = (name: Name, cents: number, points: string[]) => {
    const strong = name === "promote";
    const quiet = strong ? "text-on-primary-soft" : "text-muted-foreground";
    return (
      <li
        key={name}
        className={cn(
          "flex flex-col gap-5 rounded-2xl border-2 px-6 py-7 md:px-7",
          strong && "border-primary bg-primary text-primary-foreground",
        )}
      >
        <div>
          <Heading className="font-sans text-xl font-bold tracking-normal">
            {t(`names.${name}`)}
          </Heading>
          <p className={quiet}>{t(`tagline.${name}`)}</p>
        </div>
        <p className={quiet}>
          {t.rich("priceLine", {
            price: formatRand(cents),
            big: (text) => (
              <span
                className={cn(
                  "mr-1 font-heading text-4xl font-extrabold tracking-tight",
                  strong ? "text-primary-foreground" : "text-foreground",
                )}
              >
                {text}
              </span>
            ),
          })}
        </p>
        <ul className="grid flex-1 content-start gap-2.5">
          {points.map((point) => (
            <li key={point} className="flex items-start gap-2.5">
              <svg
                aria-hidden="true"
                viewBox="0 0 20 20"
                className={cn("mt-0.5 size-5 shrink-0", strong ? "text-highlight" : "text-primary")}
              >
                <path
                  d="M4 10.5 8.5 15 16 6"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.6"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              <span className="min-w-0">{point}</span>
            </li>
          ))}
        </ul>
        <Link
          href="/register"
          className={buttonVariants({ variant: strong ? "highlight" : "outline" })}
        >
          {t(`choose.${name}`)}
        </Link>
      </li>
    );
  };
  return (
    <ul className="grid gap-6 lg:grid-cols-3">
      {card("free", 0, [t("free.page"), t("free.bookings"), t("free.leads")])}
      {plans.map(({ plan, price_cents, min_ad_cents }) =>
        card(plan, price_cents, [
          t("allOfFree"),
          t(`short.${plan}`),
          t("report"),
          t("plusAds", { min: formatRand(min_ad_cents) }),
        ]),
      )}
    </ul>
  );
}
