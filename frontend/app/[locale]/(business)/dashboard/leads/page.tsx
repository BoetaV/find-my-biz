import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { LeadForm } from "@/components/lead-form";
import { LeadItem } from "@/components/lead-item";
import { buttonVariants } from "@/components/ui/button";
import { getOwnBusiness, requireRole, sessionApi } from "@/lib/api/server";
import { cn } from "@/lib/utils";

const VIEWS = ["open", "closed"] as const;
const PAGE_SIZE = 25;

type Props = PageProps<"/[locale]/dashboard/leads">;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Leads"))("title") };
}

async function Leads({ searchParams }: Pick<Props, "searchParams">) {
  await requireRole("owner");
  const query = await searchParams;
  const view = VIEWS.find((item) => item === query.view) ?? "open";
  const page = Math.max(1, Math.min(1000, Math.trunc(Number(query.page)) || 1));
  const business = await getOwnBusiness();
  if (!business) redirect("/dashboard");
  const { data } = await (
    await sessionApi()
  ).GET("/api/v1/owner/leads", {
    params: { query: { view, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE } },
  });
  if (!data) throw new Error("Leads request failed");
  const t = await getTranslations("Leads");
  const pageLink = (number: number) => `/dashboard/leads?view=${view}&page=${number}`;
  return (
    <>
      <details className="rounded-xl border px-4">
        <summary className="flex min-h-14 cursor-pointer items-center justify-between font-semibold">
          {t("addHeading")}
        </summary>
        <p className="pb-4">{t("addHint")}</p>
        <LeadForm />
      </details>
      <nav aria-label={t("filter")} className="flex flex-wrap gap-2">
        {VIEWS.map((item) => (
          <Link
            key={item}
            href={`/dashboard/leads?view=${item}`}
            aria-current={item === view ? "page" : undefined}
            className={cn(buttonVariants({ variant: item === view ? "default" : "outline" }))}
          >
            {t(`views.${item}`)}
          </Link>
        ))}
      </nav>
      {data.items.length === 0 ? (
        <p className="rounded-xl bg-muted p-5">{t(`empty.${view}`)}</p>
      ) : (
        <ul className="grid gap-4">
          {data.items.map((lead) => (
            // A changed status starts the form afresh.
            <LeadItem key={`${lead.id}-${lead.status}`} lead={lead} businessName={business.name} />
          ))}
        </ul>
      )}
      <div className="flex flex-wrap gap-2 empty:hidden">
        {page > 1 && (
          <Link href={pageLink(page - 1)} className={cn(buttonVariants({ variant: "outline" }))}>
            {t("previous")}
          </Link>
        )}
        {page * PAGE_SIZE < data.total && (
          <Link href={pageLink(page + 1)} className={cn(buttonVariants({ variant: "outline" }))}>
            {t("next")}
          </Link>
        )}
      </div>
    </>
  );
}

export default function LeadsPage({ searchParams }: Props) {
  const t = useTranslations("Leads");
  return (
    <div className="mx-auto grid w-full max-w-3xl gap-6">
      <Link
        href="/dashboard"
        className="inline-flex min-h-11 items-center justify-self-start text-primary underline"
      >
        {t("dashboard")}
      </Link>
      <h1 className="text-3xl">{t("title")}</h1>
      <p>{t("intro")}</p>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Leads searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
