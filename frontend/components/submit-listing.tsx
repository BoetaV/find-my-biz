"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";

export function SubmitListing() {
  const t = useTranslations();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  async function submit() {
    setBusy(true);
    const ok = await api.POST("/api/v1/owner/business/submit").then(
      ({ response }) => response.ok,
      () => false,
    );
    setFailed(!ok);
    setBusy(false);
    if (ok) router.refresh();
  }

  return (
    <div className="grid justify-items-start gap-2">
      <Button onClick={submit} disabled={busy}>
        {busy ? t("Dashboard.submitting") : t("Dashboard.submit")}
      </Button>
      <p role="alert" className="text-destructive">
        {failed && t("Form.errors.generic")}
      </p>
    </div>
  );
}
