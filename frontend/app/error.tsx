"use client";

import { useTranslations } from "next-intl";
import { Button } from "@/components/ui/button";

export default function ErrorPage() {
  const t = useTranslations("Error");
  return (
    <div className="mx-auto grid max-w-md justify-items-start gap-4 px-4 py-12">
      <h1 className="text-3xl">{t("heading")}</h1>
      <p>{t("body")}</p>
      <Button onClick={() => window.location.reload()}>{t("retry")}</Button>
    </div>
  );
}
