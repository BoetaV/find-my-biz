import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { OneRating } from "@/components/rating";
import { useDates } from "@/lib/dates";

type Props = {
  review: { name: string; rating: number; text: string; written_at: string; reply: string | null };
  business: string;
  children?: ReactNode;
};

/** One review as everyone sees it. Lists for owners and admins add their own buttons. */
export function ReviewText({ review, business, children }: Props) {
  const t = useTranslations("Reviews");
  const dates = useDates();
  return (
    <li className="grid gap-3 rounded-xl border p-5">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        <OneRating rating={review.rating} />
        <span className="min-w-0 text-muted-foreground break-words">
          {review.name}, {dates.date(review.written_at)}
        </span>
      </div>
      {review.text && <p className="break-words whitespace-pre-line">{review.text}</p>}
      {review.reply && (
        <div className="border-l-4 border-primary pl-3">
          <p className="font-semibold break-words">{t("replyFrom", { name: business })}</p>
          <p className="break-words whitespace-pre-line">{review.reply}</p>
        </div>
      )}
      {children}
    </li>
  );
}
