"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { useApiMessage } from "@/lib/api-message";
import { api } from "@/lib/api/client";

export function CancelBooking({ token }: { token: string }) {
  const t = useTranslations("Booking");
  const tf = useTranslations("Form.errors");
  const router = useRouter();
  const say = useApiMessage();
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string>();

  async function cancel() {
    setBusy(true);
    setFailure(undefined);
    try {
      const { data, error } = await api.POST("/api/v1/bookings/cancel", { body: { token } });
      const detail: unknown = (error as { detail?: unknown } | undefined)?.detail;
      if (data) router.refresh();
      else setFailure(typeof detail === "string" ? say(detail) : tf("generic"));
    } catch {
      setFailure(tf("network"));
    }
    setBusy(false);
  }

  return (
    <div className="grid justify-items-start gap-3">
      {asking ? (
        <>
          <p>{t("sure")}</p>
          <div className="flex flex-wrap gap-2">
            <Button variant="destructive" disabled={busy} onClick={cancel}>
              {t("yesCancel")}
            </Button>
            <Button variant="outline" disabled={busy} onClick={() => setAsking(false)}>
              {t("keep")}
            </Button>
          </div>
        </>
      ) : (
        <Button variant="outline" onClick={() => setAsking(true)}>
          {t("cancel")}
        </Button>
      )}
      <p role="alert" className="font-medium text-destructive empty:hidden">
        {failure}
      </p>
    </div>
  );
}
