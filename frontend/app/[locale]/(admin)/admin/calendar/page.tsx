import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { Suspense } from "react";
import { DemoBadge } from "@/components/demo-badge";
import { MonthNav } from "@/components/month-nav";
import { requireRole, sessionApi } from "@/lib/api/server";
import type { components } from "@/lib/api/schema";
import { formatDate, formatDayShort } from "@/lib/format";
import { localToday, monthParam, parseMonth, weeksOf } from "@/lib/month";

type Item = components["schemas"]["CalendarItem"];
type Props = PageProps<"/[locale]/admin/calendar">;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Calendar"))("title") };
}

const shortDay = (day: string) => formatDayShort(`${day}T12:00:00Z`);

function Week({ from, to, items }: { from: string; to: string; items: Item[] }) {
  const t = useTranslations("Calendar");
  const tc = useTranslations("Campaigns");
  const ts = useTranslations("Source");
  const tally = new Map<string, { ad: number; post: number }>();
  for (const { business_name: name, kind } of items) {
    const row = tally.get(name) ?? { ad: 0, post: 0 };
    row[kind] += 1;
    tally.set(name, row);
  }
  return (
    <section className="grid gap-3 rounded-xl border p-4">
      <h3 className="text-lg font-semibold">
        {t("week", { from: shortDay(from), to: shortDay(to) })}
      </h3>
      {items.length === 0 ? (
        <p className="text-muted-foreground">{t("empty")}</p>
      ) : (
        <>
          <ul className="divide-y">
            {items.map((item) => (
              <li key={item.id} className="grid gap-1 py-2">
                <Link
                  href={`/admin/campaigns/${item.id}`}
                  className="inline-flex min-h-11 min-w-0 items-center justify-self-start font-semibold break-words text-primary underline"
                >
                  {item.name}
                </Link>
                <span className="break-words">
                  {item.business_name}, {tc(`kinds.${item.kind}`)}, {ts(item.channel)},{" "}
                  {tc(`themes.${item.theme}`)} {item.is_demo && <DemoBadge />}
                </span>
                <span className="text-muted-foreground">
                  {tc(`states.${item.state}`)},{" "}
                  {t("dates", { from: formatDate(item.starts_on), to: formatDate(item.ends_on) })}
                </span>
              </li>
            ))}
          </ul>
          <ul aria-label={t("tallyLabel")} className="border-t pt-3 text-sm">
            {[...tally].map(([business, { ad, post }]) => (
              <li key={business} className="break-words">
                {t("tally", { business, ads: ad, posts: post })}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

async function Calendar({ searchParams }: Pick<Props, "searchParams">) {
  await requireRole("admin");
  const month = parseMonth((await searchParams).month) ?? `${monthParam(localToday())}-01`;
  const { data } = await (
    await sessionApi()
  ).GET("/api/v1/admin/calendar", { params: { query: { month } } });
  if (!data) throw new Error("Calendar request failed");
  return (
    <>
      <MonthNav path="/admin/calendar" month={month} />
      {weeksOf(month).map(({ from, to }) => (
        <Week
          key={from}
          from={from}
          to={to}
          items={data.filter((item) => item.starts_on <= to && item.ends_on >= from)}
        />
      ))}
    </>
  );
}

export default function CalendarPage({ searchParams }: Props) {
  const t = useTranslations("Calendar");
  return (
    <div className="grid max-w-3xl gap-5">
      <h1 className="text-3xl">{t("title")}</h1>
      <p>{t("intro")}</p>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Calendar searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
