import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { Suspense } from "react";
import { BusinessSummary } from "@/components/business-summary";
import { buttonVariants } from "@/components/ui/button";
import { requireRole, sessionApi } from "@/lib/api/server";
import { cn } from "@/lib/utils";

const STATUSES = ["pending", "active", "draft", "suspended"] as const;
const PAGE_SIZE = 50;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Admin"))("title") };
}

async function Businesses({ searchParams }: Pick<PageProps<"/[locale]/admin">, "searchParams">) {
  await requireRole("admin");
  const t = await getTranslations();
  const query = await searchParams;
  const status = STATUSES.find((item) => item === query.status);
  const page = Math.max(Number.parseInt(String(query.page ?? "1"), 10) || 1, 1);
  const { data } = await (await sessionApi()).GET("/api/v1/admin/businesses", {
    params: { query: { status, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE } },
  });
  if (!data) throw new Error("Businesses request failed");
  const link = (to: number) => ({ pathname: "/admin", query: { ...(status && { status }), page: to } });
  const tab = (active: boolean) => cn(buttonVariants({ variant: active ? "default" : "outline" }));
  return (
    <>
      <nav aria-label={t("Admin.filter")} className="flex flex-wrap gap-2">
        <Link href="/admin" className={tab(!status)} aria-current={status ? undefined : "page"}>
          {t("Admin.all")}
        </Link>
        {STATUSES.map((item) => (
          <Link
            key={item}
            href={{ pathname: "/admin", query: { status: item } }}
            className={tab(item === status)}
            aria-current={item === status ? "page" : undefined}
          >
            {t(`Status.${item}`)}
          </Link>
        ))}
      </nav>
      <p className="text-muted-foreground">{t("Admin.count", { count: data.total })}</p>
      <div className="grid gap-4 md:grid-cols-2">
        {data.items.map((business) => (
          <BusinessSummary
            key={business.id}
            business={business}
            action={
              <Link
                href={`/admin/businesses/${business.id}`}
                className={cn(buttonVariants({ variant: "outline" }), "justify-self-start")}
              >
                {t("Admin.review", { name: business.name })}
              </Link>
            }
          />
        ))}
      </div>
      <div className="flex gap-3">
        {page > 1 && (
          <Link href={link(page - 1)} className={tab(false)}>
            {t("Results.previous")}
          </Link>
        )}
        {page * PAGE_SIZE < data.total && (
          <Link href={link(page + 1)} className={tab(false)}>
            {t("Results.next")}
          </Link>
        )}
      </div>
    </>
  );
}

export default function AdminPage({ searchParams }: PageProps<"/[locale]/admin">) {
  const t = useTranslations("Admin");
  return (
    <div className="grid gap-5">
      <h1 className="text-3xl">{t("title")}</h1>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Businesses searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
