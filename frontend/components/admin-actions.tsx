"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useId, useState } from "react";
import { FormField } from "@/components/form-field";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";

type Status = components["schemas"]["BusinessStatus"];

function useAction() {
  const t = useTranslations("Form.errors");
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  async function run(send: () => Promise<{ data?: unknown; error?: unknown }>) {
    setBusy(true);
    setError(undefined);
    try {
      const result = await send();
      const detail = (result.error as { detail?: unknown } | undefined)?.detail;
      if (result.data) router.refresh();
      else setError(typeof detail === "string" ? detail : t("invalid"));
    } catch {
      setError(t("network"));
    }
    setBusy(false);
  }
  return { busy, error, run };
}

export function RegistrationCheck({ id }: { id: string }) {
  const t = useTranslations("Admin");
  const { busy, error, run } = useAction();
  const [expires, setExpires] = useState("");
  const check = (verified: boolean) =>
    run(() =>
      api.POST("/api/v1/admin/registrations/{registration_id}/check", {
        params: { path: { registration_id: id } },
        body: { verified, expires_on: verified && expires ? expires : null },
      }),
    );
  return (
    <div className="grid gap-3">
      <FormField
        id={`expiry-${id}`}
        label={t("expiry")}
        type="date"
        value={expires}
        onChange={(event) => setExpires(event.target.value)}
      />
      <div className="flex flex-wrap gap-2">
        <Button disabled={busy} onClick={() => check(true)}>
          {t("markVerified")}
        </Button>
        <Button variant="outline" disabled={busy} onClick={() => check(false)}>
          {t("markRejected")}
        </Button>
      </div>
      <p role="alert" className="font-medium text-destructive">
        {error}
      </p>
    </div>
  );
}

export function SecondTradeDecision({ id, trade }: { id: string; trade: string }) {
  const t = useTranslations("Admin");
  const { busy, error, run } = useAction();
  const decide = (approved: boolean) =>
    run(() =>
      api.POST("/api/v1/admin/businesses/{business_id}/second-trade", {
        params: { path: { business_id: id } },
        body: { approved },
      }),
    );
  return (
    <section className="grid gap-3 rounded-xl border p-4">
      <h2 className="text-2xl">{t("secondTrade")}</h2>
      <p>{t("secondTradeAsk", { trade })}</p>
      <div className="flex flex-wrap gap-2">
        <Button disabled={busy} onClick={() => decide(true)}>
          {t("approveTrade")}
        </Button>
        <Button variant="outline" disabled={busy} onClick={() => decide(false)}>
          {t("refuseTrade")}
        </Button>
      </div>
      <p role="alert" className="font-medium text-destructive empty:hidden">
        {error}
      </p>
    </section>
  );
}

type Typed = components["schemas"]["TypedService"];

/** Puts a job that owners typed on the list of its trade. */
export function AddToList({ trade, trade_slug, name }: Omit<Typed, "count">) {
  const t = useTranslations("AdminOverview");
  const { busy, error, run } = useAction();
  return (
    <>
      <Button
        variant="outline"
        disabled={busy}
        aria-label={t("addToListLabel", { name, trade })}
        onClick={() =>
          run(() => api.POST("/api/v1/admin/trade-services", { body: { trade: trade_slug, name } }))
        }
      >
        {t("addToList")}
      </Button>
      <p role="alert" className="w-full font-medium text-destructive empty:hidden">
        {error}
      </p>
    </>
  );
}

const ACTIONS = {
  draft: [],
  pending: [
    ["active", "approve"],
    ["draft", "sendBack"],
  ],
  active: [["suspended", "suspend"]],
  suspended: [["active", "restore"]],
} as const satisfies Record<Status, readonly (readonly [Status, string])[]>;

export function BusinessDecision({ id, status }: { id: string; status: Status }) {
  const t = useTranslations("Admin");
  const noteId = useId();
  const { busy, error, run } = useAction();
  const [note, setNote] = useState("");
  const change = (to: Status) =>
    run(async () => {
      const result = await api.POST("/api/v1/admin/businesses/{business_id}/status", {
        params: { path: { business_id: id } },
        body: { status: to, note },
      });
      if (result.data) setNote("");
      return result;
    });
  return (
    <section className="grid gap-3 rounded-xl bg-secondary p-5">
      <h2 className="text-2xl">{t("decision")}</h2>
      {status === "draft" ? (
        <p>{t("draftInfo")}</p>
      ) : (
        <>
          <Label htmlFor={noteId} className="text-base">
            {t("note")}
          </Label>
          <p id={`${noteId}-hint`} className="text-sm text-muted-foreground">
            {t("noteHint")}
          </p>
          <textarea
            id={noteId}
            rows={3}
            maxLength={500}
            aria-describedby={`${noteId}-hint`}
            value={note}
            onChange={(event) => setNote(event.target.value)}
            className="w-full rounded-lg border border-input bg-background p-3 text-base"
          />
          <div className="flex flex-wrap gap-2">
            {ACTIONS[status].map(([to, label]) => (
              <Button
                key={to}
                variant={to === "active" ? "default" : "outline"}
                disabled={busy}
                onClick={() => change(to)}
              >
                {t(label)}
              </Button>
            ))}
          </div>
          <p role="alert" className="font-medium text-destructive">
            {error}
          </p>
        </>
      )}
    </section>
  );
}
