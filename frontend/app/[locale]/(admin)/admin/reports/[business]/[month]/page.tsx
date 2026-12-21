import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { MonthReport } from "@/components/month-report";
import { ReportForm } from "@/components/report-form";
import { requireRole, sessionApi } from "@/lib/api/server";
import { parseMonth } from "@/lib/month";

type Props = PageProps<"/[locale]/admin/reports/[business]/[month]">;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Reports"))("title") };
}

async function Report({ params }: Pick<Props, "params">) {
  await requireRole("admin");
  const path = await params;
  const month = parseMonth(path.month);
  if (!month) notFound();
  const { data, response } = await (
    await sessionApi()
  ).GET("/api/v1/admin/reports/{business_id}/{month}", {
    params: { path: { business_id: path.business, month } },
  });
  if (response.status === 404 || response.status === 422) notFound();
  if (!data) throw new Error("Report request failed");
  const { report } = data;
  return (
    <>
      <h1 className="text-3xl break-words">{report.business_name}</h1>
      <MonthReport report={report} />
      <ReportForm businessId={path.business} month={month} report={data} />
    </>
  );
}

export default function ReportPage({ params }: Props) {
  const t = useTranslations("Reports");
  return (
    <div className="grid max-w-3xl gap-6">
      <Link
        href="/admin/reports"
        className="inline-flex min-h-11 items-center justify-self-start text-primary underline"
      >
        {t("back")}
      </Link>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Report params={params} />
      </Suspense>
    </div>
  );
}
