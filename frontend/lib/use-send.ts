"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { useApiMessage } from "@/lib/api-message";

type Result = { error?: unknown; response: Response };

/** Sends one request at a time, and keeps a message to show when it fails. */
export function useSend() {
  const t = useTranslations("Form.errors");
  const say = useApiMessage();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string>();

  async function send(request: () => Promise<Result>) {
    setBusy(true);
    setFailure(undefined);
    let ok = false;
    try {
      const { error, response } = await request();
      ok = response.ok;
      // The API's own sentences are safe to show. Lists of field errors are not readable.
      const detail: unknown = (error as { detail?: unknown } | undefined)?.detail;
      if (!ok) setFailure(typeof detail === "string" ? say(detail) : t("invalid"));
    } catch {
      setFailure(t("network"));
    }
    setBusy(false);
    return ok;
  }
  return { busy, failure, send };
}
