import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { Suspense } from "react";
import { ProspectForm } from "@/components/prospect-form";
import { buttonVariants } from "@/components/ui/button";
import { getSearchOptions, requireRole, sessionApi } from "@/lib/api/server";
import { formatDate } from "@/lib/format";
import { STAGES } from "@/lib/lead-forms";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 50;

type Props = PageProps<"/[locale]/admin/prospects">;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Prospects"))("title") };
}

async function Prospects({ searchParams }: Pick<Props, "searchParams">) {
  await requireRole("admin");
  const query = await searchParams;
  const due = query.due === "1";
  const stage = STAGES.find((item) => item === query.stage);
  const page = Math.max(1, Math.min(1000, Math.trunc(Number(query.page)) || 1));
  const [{ data }, { categories, places }] = await Promise.all([
    (await sessionApi()).GET("/api/v1/admin/prospects", {
      params: { query: { due, stage, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE } },
    }),
    getSearchOptions(),
  ]);
  if (!data) throw new Error("Prospects request failed");
  const t = await getTranslations("Prospects");
  const byName = (a: { name: string }, b: { name: string }) => a.name.localeCompare(b.name);
  const pick = ({ slug, name }: { slug: string; name: string }) => ({ slug, name });
  const trades = categories.flatMap((category) => category.trades.map(pick)).sort(byName);
  const towns = places
    .filter(({ kind }) => kind === "town")
    .map(pick)
    .sort(byName);
  const link = (values: Record<string, string>) => ({ pathname: "/admin/prospects", query: values });
  const filters = [
    { key: "all", active: !due && !stage, href: link({}), text: t("all") },
    { key: "due", active: due, href: link({ due: "1" }), text: t("due") },
    ...STAGES.map((item) => ({
      key: item,
      active: item === stage,
      href: link({ stage: item }),
      text: t(`stages.${item}`),
    })),
  ];
  const current: Record<string, string> = { ...(due && { due: "1" }), ...(stage && { stage }) };
  return (
    <>
      <details className="rounded-xl border px-4">
        <summary className="flex min-h-14 cursor-pointer items-center justify-between font-semibold">
          {t("new")}
        </summary>
        <ProspectForm trades={trades} towns={towns} />
      </details>
      <nav aria-label={t("filter")} className="flex flex-wrap gap-2">
        {filters.map((filter) => (
          <Link
            key={filter.key}
            href={filter.href}
            aria-current={filter.active ? "page" : undefined}
            className={cn(buttonVariants({ variant: filter.active ? "default" : "outline" }))}
          >
            {filter.text}
          </Link>
        ))}
      </nav>
      <p className="text-muted-foreground">{t("count", { count: data.total })}</p>
      <ul className="grid gap-4">
        {data.items.map((prospect) => (
          <li key={prospect.id} className="grid gap-2 rounded-xl border p-4">
            <div className="flex flex-wrap justify-between gap-x-6">
              <h2 className="min-w-0 text-xl break-words">{prospect.business_name}</h2>
              <span className="font-semibold">{t("score", { score: prospect.score })}</span>
            </div>
            <p className="text-muted-foreground">
              {prospect.trade.name}, {prospect.town.name}. {t(`stages.${prospect.stage}`)}
            </p>
            {prospect.stage === "do_not_contact" ? (
              <p className="font-medium text-destructive">{t("doNotContact")}</p>
            ) : (
              <>
                <p>
                  {prospect.contact_name && `${prospect.contact_name}, `}
                  <a
                    href={`tel:${prospect.phone}`}
                    className="inline-flex min-h-11 items-center text-primary underline"
                  >
                    {prospect.phone}
                  </a>
                </p>
                {prospect.next_action_on && (
                  <p className={cn(prospect.is_due && "font-medium text-destructive")}>
                    {t("nextOn", { date: formatDate(prospect.next_action_on) })}
                  </p>
                )}
                {prospect.consent !== "given" && <p>{t(`contactRule.${prospect.consent}`)}</p>}
                {prospect.notes && (
                  <p className="break-words whitespace-pre-line">{prospect.notes}</p>
                )}
                <details>
                  <summary className="flex min-h-11 cursor-pointer items-center text-primary underline">
                    {t("edit", { name: prospect.business_name })}
                  </summary>
                  <ProspectForm prospect={prospect} trades={trades} towns={towns} />
                </details>
              </>
            )}
          </li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2 empty:hidden">
        {page > 1 && (
          <Link
            href={link({ ...current, page: String(page - 1) })}
            className={cn(buttonVariants({ variant: "outline" }))}
          >
            {t("previous")}
          </Link>
        )}
        {page * PAGE_SIZE < data.total && (
          <Link
            href={link({ ...current, page: String(page + 1) })}
            className={cn(buttonVariants({ variant: "outline" }))}
          >
            {t("next")}
          </Link>
        )}
      </div>
    </>
  );
}

export default function ProspectsPage({ searchParams }: Props) {
  const t = useTranslations("Prospects");
  return (
    <div className="grid max-w-3xl gap-5">
      <h1 className="text-3xl">{t("title")}</h1>
      <p>{t("intro")}</p>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Prospects searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
