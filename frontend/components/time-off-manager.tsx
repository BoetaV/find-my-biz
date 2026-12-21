"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { FormField } from "@/components/form-field";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { formatDay, formatTime, localInputToIso } from "@/lib/format";

type Row = components["schemas"]["TimeOffOut"];

export function TimeOffManager({ rows }: { rows: Row[] }) {
  const t = useTranslations("TimeOff");
  const te = useTranslations("Form.errors");
  const router = useRouter();
  const [from, setFrom] = useState("");
  const [until, setUntil] = useState("");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string>();

  async function run(send: () => Promise<{ error?: unknown; response: Response }>) {
    setBusy(true);
    setFailure(undefined);
    let ok = false;
    try {
      const { error, response } = await send();
      ok = response.ok;
      const detail: unknown = (error as { detail?: unknown } | undefined)?.detail;
      if (ok) router.refresh();
      else setFailure(typeof detail === "string" ? detail : te("generic"));
    } catch {
      setFailure(te("network"));
    }
    setBusy(false);
    return ok;
  }

  async function add(event: FormEvent) {
    event.preventDefault();
    if (!from || !until || from >= until) {
      setFailure(t("wrongOrder"));
      return;
    }
    const body = { starts_at: localInputToIso(from), ends_at: localInputToIso(until) };
    if (await run(() => api.POST("/api/v1/owner/time-off", { body }))) {
      setFrom("");
      setUntil("");
    }
  }

  const label = (row: Row) =>
    t("range", {
      from: `${formatDay(row.starts_at)}, ${formatTime(row.starts_at)}`,
      until: `${formatDay(row.ends_at)}, ${formatTime(row.ends_at)}`,
    });

  return (
    <>
      <form method="post" noValidate onSubmit={add} className="grid gap-4 sm:grid-cols-2">
        <FormField
          id="from"
          label={t("from")}
          type="datetime-local"
          value={from}
          onChange={(event) => setFrom(event.target.value)}
        />
        <FormField
          id="until"
          label={t("until")}
          type="datetime-local"
          value={until}
          onChange={(event) => setUntil(event.target.value)}
        />
        <p role="alert" className="font-medium text-destructive empty:hidden sm:col-span-2">
          {failure}
        </p>
        <Button type="submit" disabled={busy} className="sm:justify-self-start">
          {t("add")}
        </Button>
      </form>
      <section className="grid gap-3">
        <h2 className="text-2xl">{t("planned")}</h2>
        {rows.length === 0 && <p>{t("empty")}</p>}
        <ul className="grid gap-3">
          {rows.map((row) => (
            <li key={row.id} className="grid justify-items-start gap-3 rounded-xl border p-4">
              <p className="font-semibold">{label(row)}</p>
              {row.clashes > 0 && (
                <p className="font-medium text-destructive">
                  {t("clashes", { count: row.clashes })}
                </p>
              )}
              <Button
                variant="outline"
                disabled={busy}
                aria-label={t("removeLabel", { range: label(row) })}
                onClick={() =>
                  run(() =>
                    api.DELETE("/api/v1/owner/time-off/{time_off_id}", {
                      params: { path: { time_off_id: row.id } },
                    }),
                  )
                }
              >
                {t("remove")}
              </Button>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
