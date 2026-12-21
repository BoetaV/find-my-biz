"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { useReady } from "@/lib/use-ready";
import { useSend } from "@/lib/use-send";

export function StopWhatsapp({ token }: { token: string }) {
  const t = useTranslations("Booking");
  const router = useRouter();
  const ready = useReady();
  const { busy, failure, send } = useSend();

  async function stop() {
    if (await send(() => api.POST("/api/v1/bookings/whatsapp/stop", { body: { token } }))) {
      router.refresh();
    }
  }

  return (
    <>
      <Button variant="outline" disabled={busy || !ready} onClick={stop}>
        {t("whatsappStop")}
      </Button>
      <p role="alert" className="font-medium text-destructive empty:hidden">
        {failure}
      </p>
    </>
  );
}
