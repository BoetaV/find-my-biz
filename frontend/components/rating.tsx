import { useTranslations } from "next-intl";
import type { components } from "@/lib/api/schema";

const Star = () => (
  <svg viewBox="0 0 20 20" aria-hidden="true" className="size-5 shrink-0 fill-highlight">
    <path d="M10 1.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8L10 14.9l-5.2 2.7 1-5.8L1.6 7.7l5.8-.8z" />
  </svg>
);

/** The average and the number of reviews behind it. Callers show nothing when there are none. */
export function AverageRating({ rating }: { rating: components["schemas"]["RatingOut"] }) {
  const t = useTranslations("Reviews");
  return (
    <p className="flex items-center gap-1.5">
      <Star />
      <span>{t("average", { average: rating.average.toFixed(1), count: rating.count })}</span>
    </p>
  );
}

export function OneRating({ rating }: { rating: number }) {
  const t = useTranslations("Reviews");
  return (
    <span className="flex items-center gap-1.5 font-semibold">
      <Star />
      {t("outOf", { rating })}
    </span>
  );
}
