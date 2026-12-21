import type { Metadata } from "next";
import { getLocale, getTranslations } from "next-intl/server";
import { notFound } from "next/navigation";
import { BookButton } from "@/components/book-button";
import { DemoBadge } from "@/components/demo-badge";
import { HoursTable } from "@/components/hours-table";
import { Photo } from "@/components/photo";
import { AverageRating } from "@/components/rating";
import { ReviewText } from "@/components/review-text";
import { ServiceList } from "@/components/service-list";
import { TrackClick } from "@/components/track-click";
import { VerifiedBadge } from "@/components/verified-badge";
import { WhatsappButton } from "@/components/whatsapp-button";
import { alternates } from "@/lib/alternates";
import { getBusiness } from "@/lib/api/server";
import type { components } from "@/lib/api/schema";
import { makeDates } from "@/lib/dates";
import { safeJson } from "@/lib/format";
import { languageOf, type Language, pathIn } from "@/lib/languages";
import { siteUrl } from "@/lib/site";
import { tradeName } from "@/lib/trade-names";

// Wait for the data instead of showing a loading state. A missing page is sent with "noindex".
export const instant = false;

type Props = PageProps<"/[locale]/b/[slug]">;
type Business = components["schemas"]["PublicBusinessOut"];

const names = (items: { name: string }[]) => items.map((item) => item.name).join(", ");
const tradeNames = (language: Language, items: Business["trades"]) =>
  items.map((item) => tradeName(language, item)).join(", ");

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const business = await getBusiness((await params).slug);
  if (!business) notFound();
  const t = await getTranslations("Profile");
  const language = languageOf(await getLocale());
  const path = `/b/${business.slug}`;
  const description = t("description", {
    name: business.name,
    trades: tradeNames(language, business.trades),
    areas: names(business.areas),
  }).slice(0, 300);
  const [photo] = business.photos;
  return {
    title: business.name,
    description,
    alternates: alternates(language, path),
    robots: business.is_demo ? { index: false } : undefined,
    openGraph: {
      title: business.name,
      description,
      url: pathIn(language, path),
      images: photo
        ? [{ url: `/api/v1/photos/${photo.id}`, width: photo.width, height: photo.height }]
        : ["/opengraph-image"],
    },
  };
}

function structuredData(business: Business) {
  const day = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
  return {
    "@context": "https://schema.org",
    "@type": "LocalBusiness",
    name: business.name,
    description: business.description || undefined,
    url: `${siteUrl()}/b/${business.slug}`,
    telephone: business.whatsapp_phone ?? undefined,
    image: business.photos.map((photo) => `${siteUrl()}/api/v1/photos/${photo.id}`),
    aggregateRating: business.rating
      ? {
          "@type": "AggregateRating",
          ratingValue: business.rating.average,
          reviewCount: business.rating.count,
        }
      : undefined,
    areaServed: business.areas.map((area) => ({ "@type": "City", name: area.name })),
    openingHoursSpecification: business.hours.map((rule) => ({
      "@type": "OpeningHoursSpecification",
      dayOfWeek: day[rule.weekday],
      opens: rule.opens.slice(0, 5),
      closes: rule.closes.slice(0, 5),
    })),
  };
}

export default async function BusinessPage({ params }: Props) {
  const business = await getBusiness((await params).slug);
  if (!business) notFound();
  const t = await getTranslations();
  const language = languageOf(await getLocale());
  const dates = makeDates(await getTranslations("Dates"));
  const bookable = business.services.length > 0 && business.hours.length > 0;
  return (
    <article className="grid max-w-3xl gap-10">
      <TrackClick slug={business.slug} type="view" />
      {!business.is_demo && (
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: safeJson(structuredData(business)) }}
        />
      )}
      <header className="grid justify-items-start gap-3">
        <h1 className="max-w-full text-3xl break-words md:text-4xl">{business.name}</h1>
        {business.is_demo && (
          <p className="flex flex-wrap items-center gap-2">
            <DemoBadge /> {t("Profile.demoNotice")}
          </p>
        )}
        <p className="text-lg text-muted-foreground">
          {tradeNames(language, business.trades)} · {names(business.areas)}
        </p>
        {business.rating && <AverageRating rating={business.rating} />}
        {business.verified.map((item) => (
          <VerifiedBadge key={item.type} type={item.type} />
        ))}
        {/* On a phone the buttons stay at the bottom of the screen. */}
        <div className="page-actions fixed inset-x-0 bottom-0 z-10 flex gap-2 border-t bg-background p-3 empty:hidden md:static md:border-0 md:p-0">
          {bookable && (
            <BookButton name={business.name} slug={business.slug} className="flex-1 md:flex-none" />
          )}
          {business.whatsapp_phone && (
            <WhatsappButton
              name={business.name}
              slug={business.slug}
              className="flex-1 md:flex-none"
            />
          )}
        </div>
        {business.description && (
          <p className="max-w-full break-words whitespace-pre-line">{business.description}</p>
        )}
      </header>

      <section className="grid gap-3">
        <h2 className="text-2xl">{t("Profile.services")}</h2>
        <ServiceList
          services={business.services}
          bookAt={bookable ? business.slug : undefined}
          otherJobs={business.other_jobs}
        />
      </section>

      {business.photos.length > 0 && (
        <section className="grid gap-3">
          <h2 className="text-2xl">{t("Profile.photos")}</h2>
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {business.photos.map((photo, index) => (
              <li key={photo.id}>
                <Photo
                  photo={photo}
                  alt={t("Profile.photoAlt", { number: index + 1, name: business.name })}
                  sizes="(min-width: 640px) 250px, 50vw"
                  className="aspect-square w-full rounded-lg object-cover"
                />
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="grid gap-3">
        <h2 className="text-2xl">{t("Profile.verification")}</h2>
        {business.verified.length === 0 && <p>{t("Profile.notChecked")}</p>}
        {business.verified.map((item) => (
          <p key={item.type}>
            <strong>{t(`Registration.${item.type}`)}.</strong>{" "}
            {t("Profile.checkedOn", { date: dates.date(item.checked_on) })}
          </p>
        ))}
      </section>

      <section className="grid gap-3">
        <h2 className="text-2xl">{t("Profile.hours")}</h2>
        <HoursTable hours={business.hours} />
      </section>

      <section className="grid gap-3">
        <h2 className="text-2xl">{t("Profile.areas")}</h2>
        <p>{names(business.areas)}</p>
      </section>

      <section className="grid gap-3">
        <h2 className="text-2xl">{t("Profile.reviews")}</h2>
        {business.rating ? (
          <>
            <AverageRating rating={business.rating} />
            <p>
              {t("Profile.reviewsHint")}{" "}
              {business.rating.count > business.reviews.length &&
                t("Profile.newest", { count: business.reviews.length })}
            </p>
            <ul className="grid gap-4">
              {business.reviews.map((review, index) => (
                <ReviewText key={index} review={review} business={business.name} />
              ))}
            </ul>
          </>
        ) : (
          <p>{t("Profile.noReviews")}</p>
        )}
      </section>
    </article>
  );
}
