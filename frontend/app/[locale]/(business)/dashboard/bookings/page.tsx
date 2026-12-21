import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { BookingItem } from "@/components/booking-item";
import { buttonVariants } from "@/components/ui/button";
import { getOwnBusiness, requireRole, sessionApi } from "@/lib/api/server";
import { cn } from "@/lib/utils";

const VIEWS = ["requests", "upcoming", "unfinished", "history"] as const;
const PAGE_SIZE = 25;

type Props = PageProps<"/[locale]/dashboard/bookings">;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Bookings"))("title") };
}

async function Bookings({ searchParams }: Pick<Props, "searchParams">) {
  await requireRole("owner");
  const query = await searchParams;
  const view = VIEWS.find((item) => item === query.view) ?? "requests";
  const page = Math.max(1, Math.min(1000, Math.trunc(Number(query.page)) || 1));
  const business = await getOwnBusiness();
  if (!business) redirect("/dashboard");
  const { data } = await (
    await sessionApi()
  ).GET("/api/v1/owner/bookings", {
    params: { query: { view, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE } },
  });
  if (!data) throw new Error("Bookings request failed");
  const t = await getTranslations("Bookings");
  const pageLink = (number: number) => `/dashboard/bookings?view=${view}&page=${number}`;
  return (
    <>
      <nav aria-label={t("filter")} className="flex flex-wrap gap-2">
        {VIEWS.map((item) => (
          <Link
            key={item}
            href={`/dashboard/bookings?view=${item}`}
            aria-current={item === view ? "page" : undefined}
            className={cn(buttonVariants({ variant: item === view ? "default" : "outline" }))}
          >
            {t(`views.${item}`)}
          </Link>
        ))}
      </nav>
      <p>{t(`hints.${view}`)}</p>
      {data.items.length === 0 ? (
        <p className="rounded-xl bg-muted p-5">{t(`empty.${view}`)}</p>
      ) : (
        <ul className="grid gap-4">
          {data.items.map((booking) => (
            <BookingItem key={booking.id} booking={booking} businessName={business.name} />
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

export default function BookingsPage({ searchParams }: Props) {
  const t = useTranslations("Bookings");
  return (
    <div className="mx-auto grid w-full max-w-3xl gap-6">
      <div className="flex flex-wrap justify-between gap-x-6">
        <Link
          href="/dashboard"
          className="inline-flex min-h-11 items-center text-primary underline"
        >
          {t("dashboard")}
        </Link>
        <Link
          href="/dashboard/time-off"
          className="inline-flex min-h-11 items-center text-primary underline"
        >
          {t("timeOff")}
        </Link>
      </div>
      <h1 className="text-3xl">{t("title")}</h1>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Bookings searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
