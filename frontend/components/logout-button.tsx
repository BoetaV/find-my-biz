"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";

export function LogoutButton() {
  const t = useTranslations();
  const [failed, setFailed] = useState(false);

  async function logOut() {
    const ok = await api.POST("/api/v1/auth/logout").then(
      ({ response }) => response.ok,
      () => false,
    );
    // A full page load clears private pages that the router keeps in memory.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    if (ok) window.location.assign("/login");
    else setFailed(true);
  }

  return (
    <div className="flex items-center gap-3">
      <p role="alert" className="text-sm text-destructive">
        {failed && t("Form.errors.network")}
      </p>
      <Button variant="outline" onClick={logOut}>
        {t("Nav.logout")}
      </Button>
    </div>
  );
}
