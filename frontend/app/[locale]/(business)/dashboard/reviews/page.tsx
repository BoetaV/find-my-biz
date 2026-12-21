import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { PageLinks } from "@/components/page-links";
import { AverageRating } from "@/components/rating";
import { ReviewText } from "@/components/review-text";
import { OwnerReviewTools } from "@/components/review-tools";
import { getOwnBusiness, requireRole, sessionApi } from "@/lib/api/server";
import { pageNumber } from "@/lib/page-number";

const PAGE_SIZE = 25;

type Props = PageProps<"/[locale]/dashboard/reviews">;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Reviews"))("title") };
}

async function Reviews({ searchParams }: Pick<Props, "searchParams">) {
  await requireRole("owner");
  const page = pageNumber((await searchParams).page);
  const business = await getOwnBusiness();
  if (!business) redirect("/dashboard");
  const { data } = await (
    await sessionApi()
  ).GET("/api/v1/owner/reviews", {
    params: { query: { limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE } },
  });
  if (!data) throw new Error("Reviews request failed");
  const t = await getTranslations("Reviews");
  if (data.total === 0) return <p className="rounded-xl bg-muted p-5">{t("empty")}</p>;
  return (
    <>
      {data.rating && <AverageRating rating={data.rating} />}
      <ul className="grid gap-4">
        {data.items.map((review) => (
          // A changed review starts its buttons afresh.
          <ReviewText
            key={`${review.id}-${review.written_at}`}
            review={review}
            business={business.name}
          >
            <p className="text-sm text-muted-foreground">
              {t("reference", { reference: review.reference })}
            </p>
            {review.hidden_for ? (
              <p>{t("hidden")}</p>
            ) : (
              <>
                {review.report && (
                  <p>
                    {review.checked_at ? t("checked") : t("waiting", { reason: review.report })}
                  </p>
                )}
                <OwnerReviewTools review={review} />
              </>
            )}
          </ReviewText>
        ))}
      </ul>
      <PageLinks
        page={page}
        more={page * PAGE_SIZE < data.total}
        link={(number) => `/dashboard/reviews?page=${number}`}
      />
    </>
  );
}

export default function ReviewsPage({ searchParams }: Props) {
  const t = useTranslations("Reviews");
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
        <Reviews searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
