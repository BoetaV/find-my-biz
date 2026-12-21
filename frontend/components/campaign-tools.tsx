"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { FormField } from "@/components/form-field";
import { SelectField } from "@/components/select-field";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { centsToInput, parseRand } from "@/lib/format";
import { formatMonth } from "@/lib/month";
import { useReady } from "@/lib/use-ready";
import { useSend } from "@/lib/use-send";

type Campaign = components["schemas"]["CampaignOut"];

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

/** Sending a draft to the owner, and stopping. */
export function CampaignActions({ campaign }: { campaign: Campaign }) {
  const t = useTranslations("Campaigns");
  const router = useRouter();
  const { busy, failure, send } = useSend();
  const [stopping, setStopping] = useState(false);
  const { state } = campaign;
  const params = { path: { campaign_id: campaign.id } };
  if (state === "stopped" || state === "ended") return null;

  async function act(path: "send" | "stop") {
    const ok = await send(() =>
      path === "send"
        ? api.POST("/api/v1/admin/campaigns/{campaign_id}/send", { params })
        : api.POST("/api/v1/admin/campaigns/{campaign_id}/stop", { params }),
    );
    if (ok) router.refresh();
  }

  return (
    <div className="grid gap-2">
      <div className="flex flex-wrap gap-2">
        {state === "draft" && (
          <Button disabled={busy} onClick={() => act("send")}>
            {t("send")}
          </Button>
        )}
        {stopping ? (
          <Button variant="destructive" disabled={busy} onClick={() => act("stop")}>
            {t("stopSure")}
          </Button>
        ) : (
          <Button variant="outline" disabled={busy} onClick={() => setStopping(true)}>
            {t("stop")}
          </Button>
        )}
      </div>
      {stopping && state === "running" && <p>{t("stopHint")}</p>}
      <p role="alert" className="font-medium text-destructive empty:hidden">
        {failure}
      </p>
    </div>
  );
}

const wholeNumber = (text: string) => {
  const digits = text.replace(/\s/g, "");
  if (!digits) return null;
  return /^\d{1,8}$/.test(digits) ? Number(digits) : undefined;
};

/** One month of numbers, copied from Ads Manager. */
export function FiguresForm({ campaign }: { campaign: Campaign }) {
  const t = useTranslations("Campaigns");
  const te = useTranslations("Fields.errors");
  const router = useRouter();
  const ready = useReady();
  const { busy, failure, send } = useSend();
  const [done, setDone] = useState(false);
  const { months, figures } = campaign;
  const valuesFor = (month: string) => {
    const row = figures.find((item) => item.month === month);
    return {
      month,
      spend: row ? centsToInput(row.spend_cents) : "",
      reach: String(row?.reach ?? ""),
      clicks: String(row?.link_clicks ?? ""),
    };
  };
  const [values, setValues] = useState(() => valuesFor(months.at(-1) ?? ""));
  const [checked, setChecked] = useState(false);
  const change = (part: Partial<typeof values>) => {
    setDone(false);
    setValues({ ...values, ...part });
  };
  const spend_cents = campaign.kind === "post" ? 0 : parseRand(values.spend);
  const reach = wholeNumber(values.reach);
  const link_clicks = wholeNumber(values.clicks);

  async function save(event: FormEvent) {
    event.preventDefault();
    setChecked(true);
    if (spend_cents === null || reach === undefined || link_clicks === undefined) return;
    const ok = await send(() =>
      api.PUT("/api/v1/admin/campaigns/{campaign_id}/figures", {
        params: { path: { campaign_id: campaign.id } },
        body: { month: values.month, spend_cents, reach, link_clicks },
      }),
    );
    setDone(ok);
    if (ok) router.refresh();
  }

  return (
    <form method="post" noValidate onSubmit={save}>
      <fieldset disabled={!ready} className="grid min-w-0 gap-4 sm:grid-cols-2">
        <SelectField
          id="figures-month"
          label={t("month")}
          value={values.month}
          onChange={(event) => {
            setDone(false);
            setChecked(false);
            setValues(valuesFor(event.target.value));
          }}
          options={months.map((month) => [month, formatMonth(month)] as const)}
        />
        {campaign.kind === "ad" && (
          <FormField
            id="figures-spend"
            label={t("spend")}
            inputMode="decimal"
            value={values.spend}
            onChange={(event) => change({ spend: event.target.value })}
            error={checked && spend_cents === null ? te("amount") : undefined}
          />
        )}
        <FormField
          id="figures-reach"
          label={t("reach")}
          inputMode="numeric"
          value={values.reach}
          onChange={(event) => change({ reach: event.target.value })}
          error={checked && reach === undefined ? te("count") : undefined}
        />
        <FormField
          id="figures-clicks"
          label={t("linkClicks")}
          inputMode="numeric"
          value={values.clicks}
          onChange={(event) => change({ clicks: event.target.value })}
          error={checked && link_clicks === undefined ? te("count") : undefined}
        />
        <div className="flex flex-wrap items-center gap-3 sm:col-span-2">
          <Button type="submit" variant="outline" disabled={busy}>
            {t("saveFigures")}
          </Button>
          <span role="status">{done && t("saved")}</span>
        </div>
        <p role="alert" className="font-medium text-destructive empty:hidden sm:col-span-2">
          {failure}
        </p>
      </fieldset>
    </form>
  );
}
