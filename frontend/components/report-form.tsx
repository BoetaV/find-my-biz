"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { TextField } from "@/components/text-field";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { useReady } from "@/lib/use-ready";
import { useSend } from "@/lib/use-send";

type Props = {
  businessId: string;
  month: string;
  report: components["schemas"]["AdminReportOut"];
};

export function ReportForm({ businessId, month, report: { report, can_publish } }: Props) {
  const t = useTranslations("Reports");
  const te = useTranslations("Fields.errors");
  const router = useRouter();
  const ready = useReady();
  const { busy, failure, send } = useSend();
  const [worked, setWorked] = useState(report.worked);
  const [next, setNext] = useState(report.next_change);
  const [checked, setChecked] = useState(false);
  const published = report.published_at !== null;
  const errorFor = (text: string) => (checked && text.trim().length < 2 ? te("sentence") : "");

  async function save(publish: boolean) {
    setChecked(true);
    if (worked.trim().length < 2 || next.trim().length < 2) return;
    const ok = await send(() =>
      api.PUT("/api/v1/admin/reports/{business_id}/{month}", {
        params: { path: { business_id: businessId, month } },
        body: { worked: worked.trim(), next_change: next.trim(), publish },
      }),
    );
    if (ok) router.refresh();
  }

  return (
    <form
      method="post"
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        void save(false);
      }}
    >
      <fieldset disabled={!ready} className="grid min-w-0 gap-4">
        <TextField
          id="report-worked"
          label={t("worked")}
          hint={t("wordsHint")}
          maxLength={300}
          value={worked}
          onChange={(event) => setWorked(event.target.value)}
          error={errorFor(worked)}
        />
        <TextField
          id="report-next"
          label={t("next")}
          maxLength={300}
          value={next}
          onChange={(event) => setNext(event.target.value)}
          error={errorFor(next)}
        />
        {(published || !can_publish) && <p>{t(published ? "isPublished" : "notOver")}</p>}
        <div className="flex flex-wrap gap-2">
          <Button type="submit" variant={published ? "default" : "outline"} disabled={busy}>
            {t(published ? "saveChanges" : "save")}
          </Button>
          {!published && can_publish && (
            <Button disabled={busy} onClick={() => save(true)}>
              {t("publish")}
            </Button>
          )}
        </div>
        <p role="alert" className="font-medium text-destructive empty:hidden">
          {failure}
        </p>
      </fieldset>
    </form>
  );
}
