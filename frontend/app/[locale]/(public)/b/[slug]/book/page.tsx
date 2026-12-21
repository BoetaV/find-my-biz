import type { Metadata } from "next";
import { getLocale, getTranslations } from "next-intl/server";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { BookingForm } from "@/components/booking-form";
import { DemoBadge } from "@/components/demo-badge";
import { TrackClick } from "@/components/track-click";
import { WhatsappButton } from "@/components/whatsapp-button";
import { getBusiness } from "@/lib/api/server";
import { languageOf } from "@/lib/languages";
import { Link } from "@/lib/navigation";
import { serviceName } from "@/lib/service-names";

export const instant = false;

type Props = PageProps<"/[locale]/b/[slug]/book">;

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const business = await getBusiness((await params).slug);
  if (!business) notFound();
  const t = await getTranslations("Book");
  // The profile is the page to find in a search engine.
  return { title: t("title", { name: business.name }), robots: { index: false } };
}

export default async function BookPage({ params }: Props) {
  const business = await getBusiness((await params).slug);
  if (!business) notFound();
  const t = await getTranslations();
  const language = languageOf(await getLocale());
  const bookable = business.services.length > 0 && business.hours.length > 0;
  return (
    <div className="mx-auto grid w-full max-w-2xl gap-6">
      <TrackClick slug={business.slug} type="book" />
      <div className="grid min-w-0 justify-items-start gap-2">
        <Link
          href={`/b/${business.slug}`}
          className="inline-flex min-h-11 items-center text-primary underline"
        >
          {t("Book.toProfile")}
        </Link>
        <h1 className="max-w-full text-3xl break-words">
          {t("Book.title", { name: business.name })}
        </h1>
        {business.is_demo && (
          <p className="flex flex-wrap items-center gap-2">
            <DemoBadge /> {t("Profile.demoNotice")}
          </p>
        )}
      </div>
      {bookable ? (
        <Suspense>
          <BookingForm
            slug={business.slug}
            name={business.name}
            services={business.services.map((service) => ({
              ...service,
              name: serviceName(language, service.name),
            }))}
            otherJobs={business.other_jobs}
            whatsapp={business.whatsapp_updates}
          />
        </Suspense>
      ) : (
        <p>{t("Book.unavailable")}</p>
      )}
      {business.whatsapp_phone && (
        <div className="flex flex-wrap items-center gap-3 border-t pt-5">
          <p>{t("Book.ask")}</p>
          <WhatsappButton name={business.name} slug={business.slug} />
        </div>
      )}
    </div>
  );
}
