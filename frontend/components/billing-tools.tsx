"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { type FormEvent, type ReactNode, useState } from "react";
import { FormField } from "@/components/form-field";
import { SelectField } from "@/components/select-field";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { parseRand } from "@/lib/format";
import { localToday } from "@/lib/month";
import { useReady } from "@/lib/use-ready";
import { useSend } from "@/lib/use-send";

type Send = Parameters<ReturnType<typeof useSend>["send"]>[0];

/** A small form that opens in place. `check` gives back the request, or null when a field is wrong. */
function Tool({
  title,
  button,
  check,
  children,
}: {
  title: string;
  button: string;
  check: () => Send | null;
  children: ReactNode;
}) {
  const router = useRouter();
  const ready = useReady();
  const { busy, failure, send } = useSend();

  async function submit(event: FormEvent) {
    event.preventDefault();
    const request = check();
    if (request && (await send(request))) router.refresh();
  }

  return (
    <details className="rounded-lg border px-4">
      <summary className="flex min-h-11 cursor-pointer items-center font-semibold">{title}</summary>
      <form method="post" noValidate onSubmit={submit} className="pt-2 pb-4">
        <fieldset disabled={!ready} className="grid min-w-0 gap-4">
          {children}
          <Button type="submit" disabled={busy} className="justify-self-start">
            {button}
          </Button>
          <p role="alert" className="font-medium text-destructive empty:hidden">
            {failure}
          </p>
        </fieldset>
      </form>
    </details>
  );
}

/** Text that must be filled in. `text` is null until it is. */
function useNote() {
  const te = useTranslations("Fields.errors");
  const [value, setValue] = useState("");
  const [checked, setChecked] = useState(false);
  const text = value.trim();
  const wrong = text.length < 3;
  return {
    text,
    check() {
      setChecked(true);
      return !wrong;
    },
    field: {
      value,
      maxLength: 300,
      onChange: (event: { target: { value: string } }) => setValue(event.target.value),
      error: checked && wrong ? te("sentence") : undefined,
    },
  };
}

export function RecordTransfer({ id, total }: { id: string; total: string }) {
  const t = useTranslations("AdminBilling");
  const note = useNote();
  const [day, setDay] = useState(localToday);
  return (
    <Tool
      title={t("transfer")}
      button={t("transferSave", { total })}
      check={() =>
        note.check() && day
          ? () =>
              api.POST("/api/v1/admin/invoices/{invoice_id}/transfer", {
                params: { path: { invoice_id: id } },
                body: { received_on: day, reference: note.text },
              })
          : null
      }
    >
      <p className="text-sm">{t("transferHint")}</p>
      <FormField
        id={`day-${id}`}
        label={t("receivedOn")}
        type="date"
        value={day}
        onChange={(event) => setDay(event.target.value)}
      />
      <FormField
        id={`reference-${id}`}
        label={t("bankReference")}
        {...note.field}
        maxLength={100}
      />
    </Tool>
  );
}

export function VoidInvoice({ id }: { id: string }) {
  const t = useTranslations("AdminBilling");
  const note = useNote();
  return (
    <Tool
      title={t("void")}
      button={t("voidSave")}
      check={() =>
        note.check()
          ? () =>
              api.POST("/api/v1/admin/invoices/{invoice_id}/void", {
                params: { path: { invoice_id: id } },
                body: { note: note.text },
              })
          : null
      }
    >
      <p className="text-sm">{t("voidHint")}</p>
      <FormField id={`void-${id}`} label={t("reason")} {...note.field} />
    </Tool>
  );
}

export function ResolvePayment({ id }: { id: string }) {
  const t = useTranslations("AdminBilling");
  const note = useNote();
  return (
    <Tool
      title={t("resolve")}
      button={t("resolveSave")}
      check={() =>
        note.check()
          ? () =>
              api.POST("/api/v1/admin/payments/{payment_id}/resolve", {
                params: { path: { payment_id: id } },
                body: { note: note.text },
              })
          : null
      }
    >
      <FormField id={`resolve-${id}`} label={t("whatYouDid")} {...note.field} />
    </Tool>
  );
}

export function CorrectAdMoney({ id }: { id: string }) {
  const t = useTranslations("AdminBilling");
  const te = useTranslations("Fields.errors");
  const note = useNote();
  const [direction, setDirection] = useState("add");
  const [amount, setAmount] = useState("");
  const [checked, setChecked] = useState(false);
  const cents = parseRand(amount);
  return (
    <Tool
      title={t("correct")}
      button={t("correctSave")}
      check={() => {
        setChecked(true);
        if (!note.check() || !cents) return null;
        return async () => {
          const result = await api.POST("/api/v1/admin/businesses/{business_id}/ad-money", {
            params: { path: { business_id: id } },
            body: { amount_cents: direction === "add" ? cents : -cents, note: note.text },
          });
          // Emptied, so a second click cannot book the same amount twice.
          if (result.response.ok) {
            setAmount("");
            setChecked(false);
          }
          return result;
        };
      }}
    >
      <SelectField
        id={`direction-${id}`}
        label={t("direction")}
        value={direction}
        onChange={(event) => setDirection(event.target.value)}
        options={(["add", "take"] as const).map((key) => [key, t(`directions.${key}`)] as const)}
      />
      <FormField
        id={`amount-${id}`}
        label={t("amount")}
        inputMode="decimal"
        value={amount}
        onChange={(event) => setAmount(event.target.value)}
        error={checked && !cents ? te("amount") : undefined}
      />
      <FormField id={`correct-${id}`} label={t("reason")} {...note.field} />
    </Tool>
  );
}
