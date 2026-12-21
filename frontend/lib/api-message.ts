import { useLocale, useTranslations } from "next-intl";
import { languageOf } from "@/lib/languages";

/** Sentences of the API that customers can see. The key is their translation in ApiErrors. */
export const API_SENTENCES = {
  taken: "That time is no longer free. Please choose another time",
  waiting: "You already have requests waiting for this business to answer",
  changed: "This booking has changed. Refresh the page and try again",
  noReview: "This booking cannot be reviewed",
  reviewHidden: "We hid this review, so it cannot be changed",
  tooMany: "Too many attempts. Please wait a few minutes and try again.",
} as const;

/** The API answers in English. Other languages get their own words, or a general message. */
export function useApiMessage() {
  const t = useTranslations();
  const english = languageOf(useLocale()) === "en";
  return (sentence: string) => {
    if (english) return sentence;
    const known = Object.entries(API_SENTENCES).find(([, text]) => text === sentence);
    return known
      ? t(`ApiErrors.${known[0] as keyof typeof API_SENTENCES}`)
      : t("Form.errors.generic");
  };
}
