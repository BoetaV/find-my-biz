import { useTranslations } from "next-intl";
import { BookingActions } from "@/components/booking-actions";
import { CalloutFee, Price } from "@/components/price";
import type { components } from "@/lib/api/schema";
import { formatDay, formatTime } from "@/lib/format";

type Props = { booking: components["schemas"]["OwnerBookingOut"]; businessName: string };

export function BookingItem({ booking, businessName }: Props) {
  const t = useTranslations("Bookings");
  const missed = booking.status === "requested" && booking.actions.every((a) => a !== "confirmed");
  return (
    <li className="grid gap-3 rounded-xl border p-4">
      <div className="flex flex-wrap justify-between gap-x-6 gap-y-1">
        <h3 className="font-semibold">
          {formatDay(booking.starts_at)}, {formatTime(booking.starts_at)}–
          {formatTime(booking.ends_at)}
        </h3>
        <span className="text-muted-foreground">{t(`status.${booking.status}`)}</span>
      </div>
      {missed && <p className="font-medium text-destructive">{t("tooLate")}</p>}
      {booking.whatsapp === "failed" && (
        <p className="font-medium text-destructive">{t("whatsappFailed")}</p>
      )}
      <div className="grid min-w-0 gap-1 break-words">
        <p>
          {booking.service_name}, <Price {...booking} />
        </p>
        {!!booking.callout_fee_cents && (
          <p className="text-sm text-muted-foreground">
            <CalloutFee {...booking} />
          </p>
        )}
        <p>
          {booking.customer_name}, {booking.suburb}
        </p>
        <p>
          <a
            href={`tel:${booking.customer_phone}`}
            className="inline-flex min-h-11 items-center text-primary underline"
          >
            {t("call", { phone: booking.customer_phone })}
          </a>
        </p>
        {booking.details && <p className="whitespace-pre-line">{booking.details}</p>}
        <p className="text-sm text-muted-foreground">
          {t("reference", { reference: booking.reference })}
        </p>
      </div>
      <BookingActions booking={booking} businessName={businessName} />
    </li>
  );
}
