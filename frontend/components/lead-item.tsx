"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { SelectField } from "@/components/select-field";
import { Button, buttonVariants } from "@/components/ui/button";
import { whatsappClass } from "@/components/whatsapp-button";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { formatDay, formatTime, whatsappLink } from "@/lib/format";
import { LEAD_STATUSES, LOST_REASONS } from "@/lib/lead-forms";
import { useSend } from "@/lib/use-send";
import { cn } from "@/lib/utils";

type Lead = components["schemas"]["LeadOut"];
type Status = (typeof LEAD_STATUSES)[number];
type Reason = (typeof LOST_REASONS)[number];

export function LeadItem({ lead, businessName }: { lead: Lead; businessName: string }) {
  const t = useTranslations("Leads");
  const ts = useTranslations("Source");
  const router = useRouter();
  const { busy, failure, send } = useSend();
  const [status, setStatus] = useState<Status>(lead.status === "new" ? "contacted" : lead.status);
  const [reason, setReason] = useState<Reason>(lead.lost_reason ?? "no_reply");
  const [removing, setRemoving] = useState(false);
  const params = { path: { lead_id: lead.id } };
  const since = lead.waiting_since;

  async function save(event: FormEvent) {
    event.preventDefault();
    const body = { status, lost_reason: status === "lost" ? reason : null };
    if (await send(() => api.POST("/api/v1/owner/leads/{lead_id}/status", { params, body }))) {
      router.refresh();
    }
  }

  async function remove() {
    if (await send(() => api.DELETE("/api/v1/owner/leads/{lead_id}", { params }))) router.refresh();
  }

  return (
    <li className="grid gap-3 rounded-xl border p-4">
      <div className="flex flex-wrap justify-between gap-x-6 gap-y-1">
        <h3 className="min-w-0 font-semibold break-words">{lead.customer_name}</h3>
        <span className="text-muted-foreground">
          {t(`status.${lead.status}`)}
          {lead.lost_reason && `: ${t(`reasons.${lead.lost_reason}`)}`}
        </span>
      </div>
      {lead.status === "new" && since && (
        <p className={cn(lead.is_late && "font-medium text-destructive")}>
          {t(lead.is_late ? "late" : "waiting", {
            time: `${formatDay(since)}, ${formatTime(since)}`,
          })}
        </p>
      )}
      <p className="min-w-0 break-words">
        {lead.wants && `${lead.wants}. `}
        <span className="text-muted-foreground">{t("from", { source: ts(lead.source) })}</span>
      </p>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <a
          href={whatsappLink(
            lead.customer_phone,
            t("message", { name: lead.customer_name, business: businessName }),
          )}
          rel="noreferrer"
          className={whatsappClass}
        >
          {t("whatsapp")}
        </a>
        <a
          href={`tel:${lead.customer_phone}`}
          className="inline-flex min-h-11 items-center text-primary underline"
        >
          {t("call", { phone: lead.customer_phone })}
        </a>
      </div>
      {lead.has_open_booking ? (
        <Link
          href={`/dashboard/bookings?view=${lead.status === "booked" ? "upcoming" : "requests"}`}
          className={cn(buttonVariants({ variant: "outline" }), "justify-self-start")}
        >
          {t("openBooking")}
        </Link>
      ) : (
        <form method="post" onSubmit={save} className="grid gap-3 border-t pt-3 sm:grid-cols-2">
          <SelectField
            id={`status-${lead.id}`}
            label={t("howIsIt")}
            value={status}
            onChange={(event) => setStatus(event.target.value as Status)}
            options={LEAD_STATUSES.map((item) => [item, t(`status.${item}`)] as const)}
          />
          {status === "lost" && (
            <SelectField
              id={`reason-${lead.id}`}
              label={t("why")}
              value={reason}
              onChange={(event) => setReason(event.target.value as Reason)}
              options={LOST_REASONS.map((item) => [item, t(`reasons.${item}`)] as const)}
            />
          )}
          <div className="flex flex-wrap gap-2 sm:col-span-2">
            <Button type="submit" disabled={busy}>
              {t("save")}
            </Button>
            {removing ? (
              <Button variant="destructive" disabled={busy} onClick={remove}>
                {t("removeSure")}
              </Button>
            ) : (
              <Button variant="outline" disabled={busy} onClick={() => setRemoving(true)}>
                {t("remove")}
                <span className="sr-only">: {lead.customer_name}</span>
              </Button>
            )}
          </div>
        </form>
      )}
      <p role="alert" className="font-medium text-destructive empty:hidden">
        {failure}
      </p>
    </li>
  );
}
