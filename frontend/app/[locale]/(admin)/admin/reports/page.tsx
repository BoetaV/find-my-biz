import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { Suspense } from "react";
import { DemoBadge } from "@/components/demo-badge";
import { MonthNav } from "@/components/month-nav";
import { requireRole, sessionApi } from "@/lib/api/server";
import { localToday, monthParam, parseMonth, shiftMonth } from "@/lib/month";

type Props = PageProps<"/[locale]/admin/reports">;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Reports"))("title") };
}

async function Reports({ searchParams }: Pick<Props, "searchParams">) {
  await requireRole("admin");
  // Last month is the one to write about.
  const month = parseMonth((await searchParams).month) ?? shiftMonth(localToday(), -1);
  const { data } = await (
    await sessionApi()
  ).GET("/api/v1/admin/reports", { params: { query: { month } } });
  if (!data) throw new Error("Reports request failed");
  const t = await getTranslations("Reports");
  return (
    <>
      <MonthNav path="/admin/reports" month={month} />
      {data.length === 0 ? (
        <p className="rounded-xl bg-muted p-5">{t("none")}</p>
      ) : (
        <ul className="divide-y rounded-xl border px-4">
          {data.map((row) => (
            <li
              key={row.business_id}
              className="flex flex-wrap items-center justify-between gap-x-4 py-2"
            >
              <Link
                href={`/admin/reports/${row.business_id}/${monthParam(month)}`}
                className="inline-flex min-h-11 min-w-0 items-center break-words text-primary underline"
              >
                {row.business_name}
              </Link>
              <span className="flex items-center gap-2">
                {row.is_demo && <DemoBadge />}
                {t(`states.${row.state}`)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

export default function ReportsPage({ searchParams }: Props) {
  const t = useTranslations("Reports");
  return (
    <div className="grid max-w-3xl gap-5">
      <h1 className="text-3xl">{t("title")}</h1>
      <p>{t("intro")}</p>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Reports searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
