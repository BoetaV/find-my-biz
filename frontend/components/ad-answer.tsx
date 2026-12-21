"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { TextField } from "@/components/text-field";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { useReady } from "@/lib/use-ready";
import { useSend } from "@/lib/use-send";

/** The owner's written yes, or what should change. */
export function AdAnswer({ id, sentAt }: { id: string; sentAt: string }) {
  const t = useTranslations("Ads");
  const te = useTranslations("Fields.errors");
  const router = useRouter();
  const ready = useReady();
  const { busy, failure, send } = useSend();
  const [asking, setAsking] = useState(false);
  const [note, setNote] = useState("");
  const [wrong, setWrong] = useState(false);

  async function answer(reply: "approved" | "changes") {
    const text = reply === "changes" ? note.trim() : "";
    setWrong(reply === "changes" && text.length < 2);
    if (reply === "changes" && text.length < 2) return;
    const ok = await send(() =>
      api.POST("/api/v1/owner/campaigns/{campaign_id}/answer", {
        params: { path: { campaign_id: id } },
        body: { answer: reply, note: text, sent_at: sentAt },
      }),
    );
    if (ok) router.refresh();
  }

  return (
    <div className="grid gap-3">
      {asking ? (
        <>
          <TextField
            id={`change-${id}`}
            label={t("change")}
            maxLength={300}
            value={note}
            onChange={(event) => setNote(event.target.value)}
            error={wrong ? te("sentence") : undefined}
          />
          <Button disabled={busy} onClick={() => answer("changes")} className="justify-self-start">
            {t("sendChange")}
          </Button>
        </>
      ) : (
        <>
          <p className="text-sm">{t("confirm")}</p>
          <div className="flex flex-wrap gap-2">
            <Button disabled={busy || !ready} onClick={() => answer("approved")}>
              {t("approve")}
            </Button>
            <Button variant="outline" disabled={busy || !ready} onClick={() => setAsking(true)}>
              {t("ask")}
            </Button>
          </div>
        </>
      )}
      <p role="alert" className="font-medium text-destructive empty:hidden">
        {failure}
      </p>
    </div>
  );
}
