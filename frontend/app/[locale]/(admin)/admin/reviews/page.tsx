import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { Suspense } from "react";
import { DemoBadge } from "@/components/demo-badge";
import { PageLinks } from "@/components/page-links";
import { ReviewText } from "@/components/review-text";
import { AdminReviewTools } from "@/components/review-tools";
import { buttonVariants } from "@/components/ui/button";
import { requireRole, sessionApi } from "@/lib/api/server";
import { pageNumber } from "@/lib/page-number";
import { cn } from "@/lib/utils";

const VIEWS = ["reported", "hidden", "all"] as const;
const PAGE_SIZE = 25;

type Props = PageProps<"/[locale]/admin/reviews">;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("AdminReviews"))("title") };
}

async function Reviews({ searchParams }: Pick<Props, "searchParams">) {
  await requireRole("admin");
  const query = await searchParams;
  const view = VIEWS.find((item) => item === query.view) ?? "reported";
  const page = pageNumber(query.page);
  const { data } = await (
    await sessionApi()
  ).GET("/api/v1/admin/reviews", {
    params: { query: { view, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE } },
  });
  if (!data) throw new Error("Reviews request failed");
  const t = await getTranslations("AdminReviews");
  return (
    <>
      <nav aria-label={t("filter")} className="flex flex-wrap gap-2">
        {VIEWS.map((item) => (
          <Link
            key={item}
            href={`/admin/reviews?view=${item}`}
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
          {data.items.map((review) => (
            <ReviewText key={review.id} review={review} business={review.business_name}>
              <p className="flex flex-wrap items-center gap-2">
                <Link href={`/b/${review.business_slug}`} className="text-primary underline">
                  {review.business_name}
                </Link>
                {review.is_demo && <DemoBadge />}
              </p>
              {review.report && (
                <p className="break-words">{t("report", { reason: review.report })}</p>
              )}
              {review.hidden_for && <p>{t(`hiddenFor.${review.hidden_for}`)}</p>}
              <AdminReviewTools review={review} />
            </ReviewText>
          ))}
        </ul>
      )}
      <PageLinks
        page={page}
        more={page * PAGE_SIZE < data.total}
        link={(number) => `/admin/reviews?view=${view}&page=${number}`}
      />
    </>
  );
}

export default function AdminReviewsPage({ searchParams }: Props) {
  const t = useTranslations("AdminReviews");
  return (
    <div className="grid max-w-3xl gap-5">
      <h1 className="text-3xl">{t("title")}</h1>
      <p>{t("intro")}</p>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Reviews searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
