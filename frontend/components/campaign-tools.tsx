"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { FormField } from "@/components/form-field";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { centsToInput, parseRand } from "@/lib/format";
import { useSend } from "@/lib/use-send";

/** Text to paste into an ad, with a copy button. The text stays selectable. */
export function CopyText({ label, text }: { label: string; text: string }) {
  const t = useTranslations("Campaigns");
  const [copied, setCopied] = useState(false);
  return (
    <div className="grid gap-1">
      <span className="text-sm text-muted-foreground">{label}</span>
      <div className="flex flex-wrap items-center gap-2">
        <code className="min-w-0 rounded-lg bg-muted p-2 text-sm break-all">{text}</code>
        <Button
          variant="outline"
          aria-label={t("copyLabel", { label })}
          onClick={() =>
            navigator.clipboard.writeText(text).then(
              () => setCopied(true),
              () => setCopied(false),
            )
          }
        >
          {copied ? t("copied") : t("copy")}
        </Button>
      </div>
    </div>
  );
}

export function SpendForm({ id, cents }: { id: string; cents: number }) {
  const t = useTranslations("Campaigns");
  const te = useTranslations("Fields.errors");
  const router = useRouter();
  const { busy, failure, send } = useSend();
  const [value, setValue] = useState(centsToInput(cents));
  const [wrong, setWrong] = useState(false);

  async function save(event: FormEvent) {
    event.preventDefault();
    const spend_cents = parseRand(value);
    setWrong(spend_cents === null);
    if (spend_cents === null) return;
    const ok = await send(() =>
      api.POST("/api/v1/admin/campaigns/{campaign_id}/spend", {
        params: { path: { campaign_id: id } },
        body: { spend_cents },
      }),
    );
    if (ok) router.refresh();
  }

  return (
    <form method="post" noValidate onSubmit={save} className="flex flex-wrap items-end gap-2">
      <FormField
        id={`spend-${id}`}
        label={t("spend")}
        inputMode="decimal"
        value={value}
        onChange={(event) => setValue(event.target.value)}
        error={wrong ? te("amount") : failure}
      />
      <Button type="submit" variant="outline" disabled={busy}>
        {t("saveSpend")}
      </Button>
    </form>
  );
}
