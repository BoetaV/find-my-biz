import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { TimeOffManager } from "@/components/time-off-manager";
import { requireRole, sessionApi } from "@/lib/api/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("TimeOff"))("title") };
}

async function TimeOff() {
  await requireRole("owner");
  const { data, response } = await (await sessionApi()).GET("/api/v1/owner/time-off");
  if (response.status === 404) redirect("/dashboard"); // No business added yet.
  if (!data) throw new Error("Time off request failed");
  return <TimeOffManager rows={data} />;
}

export default function TimeOffPage() {
  const t = useTranslations("TimeOff");
  return (
    <div className="mx-auto grid w-full max-w-3xl gap-6">
      <Link
        href="/dashboard/bookings"
        className="inline-flex min-h-11 items-center justify-self-start text-primary underline"
      >
        {t("back")}
      </Link>
      <h1 className="text-3xl">{t("title")}</h1>
      <p>{t("intro")}</p>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <TimeOff />
      </Suspense>
    </div>
  );
}
