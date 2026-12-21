import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { requireRole, sessionApi } from "@/lib/api/server";
import { formatMonth, monthParam } from "@/lib/month";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Report"))("title") };
}

async function Reports() {
  await requireRole("owner");
  const { data, response } = await (await sessionApi()).GET("/api/v1/owner/reports");
  if (response.status === 404) redirect("/dashboard"); // no business yet
  if (!data) throw new Error("Reports request failed");
  const t = await getTranslations("Report");
  if (data.length === 0) return <p className="rounded-xl bg-muted p-5">{t("empty")}</p>;
  return (
    <ul className="divide-y rounded-xl border px-4">
      {data.map((month) => (
        <li key={month}>
          <Link
            href={`/dashboard/reports/${monthParam(month)}`}
            className="flex min-h-14 items-center text-primary underline"
          >
            {formatMonth(month)}
          </Link>
        </li>
      ))}
    </ul>
  );
}

export default function ReportsPage() {
  const t = useTranslations("Report");
  return (
    <div className="mx-auto grid w-full max-w-3xl gap-6">
      <Link
        href="/dashboard"
        className="inline-flex min-h-11 items-center justify-self-start text-primary underline"
      >
        {t("back")}
      </Link>
      <h1 className="text-3xl">{t("title")}</h1>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Reports />
      </Suspense>
    </div>
  );
}
