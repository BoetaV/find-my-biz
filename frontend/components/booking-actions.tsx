"use client";

import { useTranslations } from "next-intl";
import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { whatsappClass } from "@/components/whatsapp-button";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { formatDay, formatTime, whatsappLink } from "@/lib/format";

type Booking = components["schemas"]["OwnerBookingOut"];
type Status = Booking["status"];

/** These end the booking for the customer, so the owner can say why first. */
const WITH_NOTE: Status[] = ["declined", "cancelled"];
const MESSAGES = ["requested", "confirmed", "declined", "cancelled"] as const;

type Props = { booking: Booking; businessName: string };

export function BookingActions({ booking: initial, businessName }: Props) {
  const t = useTranslations("Bookings");
  const te = useTranslations("Form.errors");
  const noteId = useId();
  const [booking, setBooking] = useState(initial);
  const [ending, setEnding] = useState<Status>();
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string>();
  const changed = booking.status !== initial.status;
  const template = MESSAGES.find((status) => status === booking.status);

  async function change(status: Status) {
    setBusy(true);
    setFailure(undefined);
    try {
      const { data, error } = await api.POST("/api/v1/owner/bookings/{booking_id}/status", {
        params: { path: { booking_id: booking.id } },
        body: { status, note: WITH_NOTE.includes(status) ? note.trim() : "" },
      });
      const detail: unknown = (error as { detail?: unknown } | undefined)?.detail;
      if (data) {
        // The booking stays on screen, so the owner can tell the customer straight away.
        setBooking(data);
        setEnding(undefined);
      } else setFailure(typeof detail === "string" ? detail : te("generic"));
    } catch {
      setFailure(te("network"));
    }
    setBusy(false);
  }

  return (
    <div className="grid gap-3">
      {changed && (
        <p role="status" className="font-semibold">
          {t(`changed.${booking.status}`)}{" "}
          {template &&
            (booking.whatsapp === "on"
              ? t("whatsapped")
              : booking.customer_email
                ? t("emailed")
                : t("tellThem"))}
        </p>
      )}
      {ending ? (
        <div className="grid gap-3 rounded-lg bg-muted p-4">
          <Label htmlFor={noteId} className="text-base">
            {t("note", { name: booking.customer_name })}
          </Label>
          <textarea
            id={noteId}
            rows={2}
            maxLength={500}
            value={note}
            onChange={(event) => setNote(event.target.value)}
            className="w-full rounded-lg border border-input bg-background p-3 text-base"
          />
          <div className="flex flex-wrap gap-2">
            <Button variant="destructive" disabled={busy} onClick={() => change(ending)}>
              {t(`sure.${ending}`)}
            </Button>
            <Button variant="outline" disabled={busy} onClick={() => setEnding(undefined)}>
              {t("back")}
            </Button>
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          {!changed &&
            booking.actions.map((status) => (
              <Button
                key={status}
                variant={status === "confirmed" || status === "completed" ? "default" : "outline"}
                disabled={busy}
                onClick={() => (WITH_NOTE.includes(status) ? setEnding(status) : change(status))}
              >
                {t(`actions.${status}`)}
              </Button>
            ))}
          {template && (
            <a
              href={whatsappLink(
                booking.customer_phone,
                t(`messages.${template}`, {
                  name: booking.customer_name,
                  business: businessName,
                  service: booking.service_name,
                  time: `${formatDay(booking.starts_at)}, ${formatTime(booking.starts_at)}`,
                  reference: booking.reference,
                }),
              )}
              rel="noreferrer"
              className={whatsappClass}
            >
              {t("whatsapp")}
            </a>
          )}
        </div>
      )}
      <p role="alert" className="font-medium text-destructive empty:hidden">
        {failure}
      </p>
    </div>
  );
}
