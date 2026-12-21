"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { useReady } from "@/lib/use-ready";
import { useSend } from "@/lib/use-send";

/** Sends the browser to the payment page. We never see card details. */
export function PayOnline({ invoiceId, total }: { invoiceId: string; total: string }) {
  const t = useTranslations("Invoice");
  const ready = useReady();
  const { busy, failure, send } = useSend();
  const [saveCard, setSaveCard] = useState(false);

  const pay = () =>
    send(async () => {
      const result = await api.POST("/api/v1/owner/invoices/{invoice_id}/checkout", {
        params: { path: { invoice_id: invoiceId } },
        body: { save_card: saveCard },
      });
      if (result.data) {
        const form = document.createElement("form");
        form.method = "post";
        form.action = result.data.url;
        for (const { name, value } of result.data.fields) {
          const input = document.createElement("input");
          Object.assign(input, { type: "hidden", name, value });
          form.append(input);
        }
        document.body.append(form);
        form.submit();
      }
      return result;
    });

  return (
    <div className="grid gap-3">
      <label className="flex min-h-11 items-start gap-3">
        <input
          type="checkbox"
          checked={saveCard}
          disabled={!ready}
          onChange={(event) => setSaveCard(event.target.checked)}
          className="mt-0.5 size-5 shrink-0 accent-primary"
        />
        <span>{t("saveCard")}</span>
      </label>
      <Button disabled={busy || !ready} onClick={pay} className="justify-self-start">
        {t("payNow", { total })}
      </Button>
      <p className="text-sm">{saveCard ? t("cardOnly") : t("methods")}</p>
      <p role="alert" className="font-medium text-destructive empty:hidden">
        {failure}
      </p>
    </div>
  );
}

export function PrintButton() {
  const t = useTranslations("Invoice");
  return (
    <Button variant="outline" onClick={() => window.print()} className="print:hidden">
      {t("print")}
    </Button>
  );
}
