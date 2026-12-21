"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { useDates } from "@/lib/dates";
import { formatTime } from "@/lib/format";

const DAYS = 14;
const LAST_PAGE = 4; // The API offers times up to 60 days ahead.

type Day = components["schemas"]["DaySlots"];
type Props = {
  slug: string;
  /** Left out for a job that is not in the list. */
  serviceId?: string;
  chosen?: string;
  onChoose: (start: string) => void;
};

const choice =
  "min-h-12 rounded-lg border border-input bg-muted px-1 font-semibold hover:border-primary aria-pressed:border-primary aria-pressed:bg-primary aria-pressed:text-primary-foreground";

/** The date in South Africa, some days from now, as "2026-12-21". */
function dayFromNow(days: number) {
  return new Date(Date.now() + (days * 24 + 2) * 3_600_000).toISOString().slice(0, 10);
}

export function TimePicker({ slug, serviceId, chosen, onChoose }: Props) {
  const t = useTranslations("Book");
  const dates = useDates();
  const [page, setPage] = useState(0);
  const [attempt, setAttempt] = useState(0);
  const [days, setDays] = useState<Day[] | "failed">();
  const [picked, setPicked] = useState<string>();

  useEffect(() => {
    let current = true;
    api
      .GET("/api/v1/businesses/{slug}/slots", {
        params: {
          path: { slug },
          query: { service_id: serviceId, from: dayFromNow(page * DAYS), days: DAYS },
        },
        cache: "no-store",
      })
      .then(
        ({ data }) => current && setDays(data?.filter((day) => day.starts.length > 0) ?? "failed"),
        () => current && setDays("failed"),
      );
    return () => {
      current = false;
    };
  }, [slug, serviceId, page, attempt]);

  function show(next: number) {
    setDays(undefined);
    setPicked(undefined);
    setPage(next);
  }

  if (!days) return <p role="status">{t("loadingTimes")}</p>;
  if (days === "failed") {
    return (
      <div className="grid justify-items-start gap-3">
        <p role="alert">{t("timesFailed")}</p>
        <Button
          onClick={() => {
            setDays(undefined);
            setAttempt(attempt + 1);
          }}
        >
          {t("retry")}
        </Button>
      </div>
    );
  }

  const day =
    days.find((item) => item.day === picked) ??
    days.find((item) => chosen && item.starts.includes(chosen)) ??
    days[0];
  const heading = day && t("timesOn", { day: dates.day(day.starts[0] ?? day.day) });
  return (
    <div className="grid gap-5">
      {day ? (
        <>
          <div
            role="group"
            aria-label={t("chooseDay")}
            className="grid grid-cols-3 gap-2 sm:grid-cols-5"
          >
            {days.map((item) => (
              <button
                key={item.day}
                type="button"
                aria-pressed={item === day}
                className={choice}
                onClick={() => setPicked(item.day)}
              >
                {dates.dayShort(item.starts[0] ?? item.day)}
              </button>
            ))}
          </div>
          <div role="group" aria-label={heading} className="grid gap-3 border-t pt-5">
            <h3 className="font-semibold">{heading}</h3>
            <div className="grid grid-cols-3 gap-2 sm:grid-cols-5">
              {day.starts.map((start) => (
                <button
                  key={start}
                  type="button"
                  aria-pressed={start === chosen}
                  className={choice}
                  onClick={() => onChoose(start)}
                >
                  {formatTime(start)}
                </button>
              ))}
            </div>
          </div>
        </>
      ) : (
        <p>{t("noTimes")}</p>
      )}
      <div className="flex flex-wrap gap-2">
        {page > 0 && (
          <Button variant="outline" onClick={() => show(page - 1)}>
            {t("earlier")}
          </Button>
        )}
        {page < LAST_PAGE && (
          <Button variant="outline" onClick={() => show(page + 1)}>
            {t("later")}
          </Button>
        )}
      </div>
    </div>
  );
}
