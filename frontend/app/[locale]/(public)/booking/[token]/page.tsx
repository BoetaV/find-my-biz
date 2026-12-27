import type { Metadata } from "next";
import { getLocale, getTranslations } from "next-intl/server";
import { notFound } from "next/navigation";
import { BookButton } from "@/components/book-button";
import { CancelBooking } from "@/components/cancel-booking";
import { DetailsList } from "@/components/details-list";
import { CalloutFee, Price } from "@/components/price";
import { OneRating } from "@/components/rating";
import { ReviewForm } from "@/components/review-form";
import { StopWhatsapp } from "@/components/stop-whatsapp";
import { WhatsappButton } from "@/components/whatsapp-button";
import { lookUpBooking } from "@/lib/api/server";
import { makeDates } from "@/lib/dates";
import { formatTime } from "@/lib/format";
import { languageOf } from "@/lib/languages";
import { Link } from "@/lib/navigation";
import { serviceName } from "@/lib/service-names";

export const instant = false;

// The address is private: whoever has it can cancel. Keep it out of search and referrers.
export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Booking");
  return {
    title: t("title"),
    robots: { index: false, follow: false },
    referrer: "no-referrer",
  };
}

export default async function BookingPage({ params }: PageProps<"/[locale]/booking/[token]">) {
  const { token } = await params;
  const booking = await lookUpBooking(token);
  if (!booking) notFound();
  const t = await getTranslations("Booking");
  const dates = makeDates(await getTranslations("Dates"));
  const name = booking.business_name;
  const service = serviceName(languageOf(await getLocale()), booking.service_name);
  const { review } = booking;
  const open = booking.status === "requested" || booking.status === "confirmed";
  return (
    <div className="mx-auto grid w-full max-w-2xl gap-6">
      <div className="grid gap-3">
        <h1 className="text-3xl break-words">{t(`heading.${booking.status}`)}</h1>
        <p className="text-lg break-words">{t(`body.${booking.status}`, { name })}</p>
        {booking.status_note && (
          <p className="border-l-4 border-highlight pl-3 break-words whitespace-pre-line">
            {t("note", { name, note: booking.status_note })}
          </p>
        )}
      </div>
      <DetailsList>
        <dt>{t("business")}</dt>
        <dd>
          <Link href={`/b/${booking.business_slug}`} className="text-primary underline">
            {name}
          </Link>
        </dd>
        <dt>{t("time")}</dt>
        <dd className="font-semibold">
          {dates.day(booking.starts_at)}, {formatTime(booking.starts_at)}
        </dd>
        <dt>{t("service")}</dt>
        <dd>
          {service}, <Price {...booking} />
          {!!booking.callout_fee_cents && (
            <span className="block text-sm text-muted-foreground">
              <CalloutFee {...booking} />
            </span>
          )}
        </dd>
        <dt>{t("area")}</dt>
        <dd>{booking.suburb}</dd>
        {booking.details && (
          <>
            <dt>{t("details")}</dt>
            <dd className="whitespace-pre-line">{booking.details}</dd>
          </>
        )}
        <dt>{t("reference")}</dt>
        <dd>{booking.reference}</dd>
      </DetailsList>
      {open && <p>{t("saveLink")}</p>}
      {open && booking.whatsapp_updates && (
        <div className="grid justify-items-start gap-3">
          <p>{t("whatsappOn")}</p>
          <StopWhatsapp token={token} />
        </div>
      )}
      {booking.status === "requested" && booking.business_phone && <p>{t("tellThem")}</p>}
      <div className="flex flex-wrap gap-2">
        {booking.business_phone && (
          <WhatsappButton
            name={name}
            phone={booking.business_phone}
            message={
              booking.status === "requested"
                ? t("messageRequest", {
                    name,
                    service,
                    time: `${dates.day(booking.starts_at)}, ${formatTime(booking.starts_at)}`,
                    reference: booking.reference,
                  })
                : t("message", { name, reference: booking.reference })
            }
          />
        )}
        {!open && <BookButton name={name} slug={booking.business_slug} />}
      </div>
      {(review || booking.can_review) && (
        <section className="grid gap-4 rounded-xl border p-5">
          <h2 className="text-2xl">{review ? t("yourReview") : t("askReview")}</h2>
          {review && (
            <div className="grid gap-3">
              <OneRating rating={review.rating} />
              {review.text && <p className="break-words whitespace-pre-line">{review.text}</p>}
              {review.reply && (
                <p className="border-l-4 border-primary pl-3 break-words whitespace-pre-line">
                  {t("note", { name, note: review.reply })}
                </p>
              )}
              {review.hidden_for && <p>{t(`hiddenFor.${review.hidden_for}`)}</p>}
            </div>
          )}
          {booking.can_review && !review?.hidden_for && (
            <ReviewForm token={token} name={booking.review_name} review={review} />
          )}
        </section>
      )}
      {booking.can_cancel && <CancelBooking token={token} />}
    </div>
  );
}
