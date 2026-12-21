import { useTranslations } from "next-intl";

/**
 * Dates in the reader's language. Many phones do not know isiXhosa day and month names, so these
 * come from the message files.
 */
export type DateTexts = ReturnType<typeof useTranslations<"Dates">>;

const DAYS = ["6", "0", "1", "2", "3", "4", "5"] as const; // Sunday first, like getUTCDay
const MONTHS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"] as const;

function partsOf(moment: string) {
  // South Africa is always two hours ahead of UTC. A date without a time is already local.
  const shift = moment.includes("T") ? 2 * 3_600_000 : 0;
  const local = new Date(Date.parse(moment) + shift);
  return {
    weekday: DAYS[local.getUTCDay() as 0],
    day: local.getUTCDate(),
    month: MONTHS[local.getUTCMonth() as 0],
    year: String(local.getUTCFullYear()),
  };
}

export function makeDates(t: DateTexts) {
  return {
    /** "Monday 21 December" */
    day(moment: string) {
      const { weekday, day, month } = partsOf(moment);
      return `${t(`days.${weekday}`)} ${day} ${t(`months.${month}`)}`;
    },
    /** "Mon 21 Dec" */
    dayShort(moment: string) {
      const { weekday, day, month } = partsOf(moment);
      return `${t(`daysShort.${weekday}`)} ${day} ${t(`monthsShort.${month}`)}`;
    },
    /** "21 December 2026" */
    date(moment: string) {
      const { day, month, year } = partsOf(moment);
      return `${day} ${t(`months.${month}`)} ${year}`;
    },
  };
}

export const useDates = () => makeDates(useTranslations("Dates"));
