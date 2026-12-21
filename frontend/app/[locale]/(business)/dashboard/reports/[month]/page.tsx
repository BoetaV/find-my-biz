import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { MonthReport } from "@/components/month-report";
import { requireRole, sessionApi } from "@/lib/api/server";
import { parseMonth } from "@/lib/month";

type Props = PageProps<"/[locale]/dashboard/reports/[month]">;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Report"))("title") };
}

async function Report({ params }: Pick<Props, "params">) {
  await requireRole("owner");
  const month = parseMonth((await params).month);
  if (!month) notFound();
  const { data, response } = await (
    await sessionApi()
  ).GET("/api/v1/owner/reports/{month}", { params: { path: { month } } });
  if (response.status === 404) notFound();
  if (!data) throw new Error("Report request failed");
  return (
    <>
      <h1 className="text-3xl break-words">{data.business_name}</h1>
      <MonthReport report={data} />
    </>
  );
}

export default function ReportPage({ params }: Props) {
  const t = useTranslations("Report");
  return (
    <div className="mx-auto grid w-full max-w-3xl gap-6">
      <Link
        href="/dashboard/reports"
        className="inline-flex min-h-11 items-center justify-self-start text-primary underline"
      >
        {t("all")}
      </Link>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Report params={params} />
      </Suspense>
    </div>
  );
}
