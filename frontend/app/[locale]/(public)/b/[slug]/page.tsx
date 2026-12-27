import type { Metadata } from "next";
import { getLocale, getTranslations } from "next-intl/server";
import { notFound } from "next/navigation";
import { BookButton } from "@/components/book-button";
import { DemoBadge } from "@/components/demo-badge";
import { HoursTable } from "@/components/hours-table";
import { Photo } from "@/components/photo";
import { ProfileHero } from "@/components/profile-hero";
import { ServiceRows, ServiceShelf } from "@/components/profile-services";
import { AverageRating } from "@/components/rating";
import { ReviewText } from "@/components/review-text";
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
import { cn } from "@/lib/utils";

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
      // What Facebook and WhatsApp show above the link: the logo, or a photo of their work.
      images: business.logo
        ? [{ url: `/api/v1/businesses/${business.slug}/share-image`, width: 1200, height: 630 }]
        : photo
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
    logo: business.logo ? `${siteUrl()}/api/v1/photos/${business.logo.id}` : undefined,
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
  const bookAt = bookable ? business.slug : undefined;
  const featured = business.services.find((service) => service.featured && service.photo);
  const shelf = business.services.filter((service) => service.photo && service !== featured);
  const rows = business.services.filter((service) => !service.photo);
  // The first part stands at the top. Anything after an empty line belongs with the prices.
  const [intro, ...notes] = business.description.split(/\n\s*\n/);
  const listRows = rows.length > 0 || (bookable && business.other_jobs);
  return (
    <article className="page-wide">
      <TrackClick slug={business.slug} type="view" />
      {!business.is_demo && (
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: safeJson(structuredData(business)) }}
        />
      )}
      <ProfileHero
        featured={featured}
        photo={business.photos[0]}
        photoAlt={t("Profile.photoAlt", { number: 1, name: business.name })}
        bookAt={bookAt}
      >
        <h1 className="w-full max-w-130 text-3xl break-words md:text-4xl">
          {business.logo ? (
            <Photo
              photo={business.logo}
              alt={business.name}
              eager
              sizes="(min-width: 640px) 520px, 100vw"
              className="max-h-60 w-full object-contain object-left"
            />
          ) : (
            business.name
          )}
        </h1>
        {business.is_demo && (
          <p className="flex flex-wrap items-center gap-2">
            <DemoBadge /> {t("Profile.demoNotice")}
          </p>
        )}
        <p className="text-lg font-semibold">
          {t("Profile.in", {
            trades: tradeNames(language, business.trades),
            areas: names(business.areas),
          })}
        </p>
        {business.rating && <AverageRating rating={business.rating} />}
        {business.verified.map((item) => (
          <VerifiedBadge key={item.type} type={item.type} />
        ))}
        {intro && (
          <p className="max-w-full break-words whitespace-pre-line text-muted-foreground">
            {intro}
          </p>
        )}
        {/* On a phone the buttons stay at the bottom of the screen. */}
        <div className="page-actions fixed inset-x-0 bottom-0 z-10 flex gap-2 border-t bg-background p-3 empty:hidden md:static md:border-0 md:p-0">
          {bookable && (
            <BookButton
              name={business.name}
              slug={business.slug}
              className="flex-1 md:min-w-36 md:flex-none"
            />
          )}
          {business.whatsapp_phone && (
            <WhatsappButton
              name={business.name}
              slug={business.slug}
              className="flex-1 md:min-w-36 md:flex-none"
            />
          )}
        </div>
      </ProfileHero>

      {shelf.length > 0 && (
        <section className="container-page grid gap-2 py-10 md:gap-8 md:py-14">
          <h2 className="text-3xl">{t("Profile.services")}</h2>
          <ServiceShelf services={shelf} bookAt={bookAt} />
        </section>
      )}

      {(listRows || notes.length > 0) && (
        <section className="bg-foreground py-10 text-background [--ring:var(--background)] md:py-14">
          <div className="container-page grid gap-x-12 gap-y-6 md:grid-cols-[minmax(0,4fr)_minmax(0,8fr)]">
            <div className="grid content-start gap-3">
              <h2 className="text-3xl">
                {t(shelf.length > 0 ? "Profile.moreServices" : "Profile.services")}
              </h2>
              {notes.length > 0 && (
                <p className="break-words whitespace-pre-line text-on-dark-soft">
                  {notes.join("\n\n")}
                </p>
              )}
            </div>
            {listRows && (
              <ServiceRows services={rows} bookAt={bookAt} otherJobs={business.other_jobs} />
            )}
          </div>
        </section>
      )}

      {business.photos.length > 0 && (
        <section className="container-page grid gap-4 pt-10 md:pt-14">
          <h2 className="text-3xl">{t("Profile.photos")}</h2>
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {business.photos.map((photo, index) => (
              <li key={photo.id}>
                <Photo
                  photo={photo}
                  alt={t("Profile.photoAlt", { number: index + 1, name: business.name })}
                  sizes="(min-width: 640px) 360px, 50vw"
                  className="aspect-square w-full rounded-lg object-cover"
                />
              </li>
            ))}
          </ul>
        </section>
      )}

      <div
        className={cn(
          "container-page grid gap-10 py-10 md:py-14",
          business.flyer && "lg:grid-cols-[22rem_minmax(0,1fr)] lg:gap-20",
        )}
      >
        {business.flyer && (
          <a
            href={`/api/v1/photos/${business.flyer.id}`}
            target="_blank"
            aria-label={t("Profile.flyerOpen", { name: business.name })}
            className="block w-full max-w-88 self-start border"
          >
            <Photo
              photo={business.flyer}
              alt={t("Profile.flyerAlt", { name: business.name })}
              sizes="352px"
              className="w-full"
            />
          </a>
        )}
        <div className="grid content-start gap-x-12 gap-y-10 md:grid-cols-2">
          <section className="grid content-start gap-3">
            <h2 className="text-2xl">{t("Profile.hours")}</h2>
            <HoursTable hours={business.hours} />
          </section>

          <section className="grid content-start gap-3">
            <h2 className="text-2xl">{t("Profile.areas")}</h2>
            <p>{names(business.areas)}</p>
          </section>

          <section className="grid content-start gap-3">
            <h2 className="text-2xl">{t("Profile.verification")}</h2>
            {business.verified.length === 0 && <p>{t("Profile.notChecked")}</p>}
            {business.verified.map((item) => (
              <p key={item.type}>
                <strong>{t(`Registration.${item.type}`)}.</strong>{" "}
                {t("Profile.checkedOn", { date: dates.date(item.checked_on) })}
              </p>
            ))}
          </section>

          <section className="grid content-start gap-3">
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
        </div>
      </div>
    </article>
  );
}
