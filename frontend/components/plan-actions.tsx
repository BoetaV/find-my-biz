"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { useReady } from "@/lib/use-ready";
import { useSend } from "@/lib/use-send";

/** Cancelling asks once more. Removing a card does not: it can simply be saved again. */
export function PlanActions({ canCancel, hasCard }: { canCancel: boolean; hasCard: boolean }) {
  const t = useTranslations("Billing");
  const router = useRouter();
  const ready = useReady();
  const { busy, failure, send } = useSend();
  const [sure, setSure] = useState(false);

  async function act(what: "cancel" | "card") {
    const ok = await send(() =>
      what === "cancel"
        ? api.POST("/api/v1/owner/subscription/cancel")
        : api.DELETE("/api/v1/owner/card"),
    );
    if (ok) {
      setSure(false);
      router.refresh();
    }
  }

  return (
    <div className="grid gap-2">
      {sure && <p>{t("cancelHint")}</p>}
      <div className="flex flex-wrap gap-2 empty:hidden">
        {hasCard && (
          <Button variant="outline" disabled={busy || !ready} onClick={() => act("card")}>
            {t("removeCard")}
          </Button>
        )}
        {canCancel &&
          (sure ? (
            <>
              <Button variant="destructive" disabled={busy} onClick={() => act("cancel")}>
                {t("cancelSure")}
              </Button>
              <Button variant="outline" disabled={busy} onClick={() => setSure(false)}>
                {t("keep")}
              </Button>
            </>
          ) : (
            <Button variant="outline" disabled={busy || !ready} onClick={() => setSure(true)}>
              {t("cancel")}
            </Button>
          ))}
      </div>
      <p role="alert" className="font-medium text-destructive empty:hidden">
        {failure}
      </p>
    </div>
  );
}
