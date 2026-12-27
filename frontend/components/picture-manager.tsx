"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { type ChangeEvent, useState } from "react";
import { Photo } from "@/components/photo";
import { Button, buttonVariants } from "@/components/ui/button";
import type { components } from "@/lib/api/schema";
import { resizePhoto } from "@/lib/resize-photo";
import { cn } from "@/lib/utils";

type Business = components["schemas"]["OwnBusinessOut"];
type Place = { path: string; what: string; photo: components["schemas"]["PhotoOut"] | null };

/** The logo, the price list and one picture for each service. Each place holds one picture. */
export function PictureManager({ business }: { business: Business }) {
  const t = useTranslations();
  const router = useRouter();
  const [busy, setBusy] = useState<string>();
  const [error, setError] = useState<string>();
  const places: Place[] = [
    { path: "pictures/logo", what: t("Pictures.logo"), photo: business.logo },
    { path: "pictures/flyer", what: t("Pictures.flyer"), photo: business.flyer },
    ...business.services.map(({ id, name, photo }) => ({
      path: `services/${id}/picture`,
      what: t("Pictures.service", { name }),
      photo,
    })),
  ];

  async function send(path: string, method: "PUT" | "DELETE", file?: File) {
    setBusy(path);
    setError(undefined);
    try {
      const body = file && (await resizePhoto(file, true));
      const response = await fetch(`/api/v1/owner/${path}`, { method, body });
      if (response.status === 413) setError(t("Photos.tooLarge"));
      else if (response.status === 409) setError(t("Photos.failed"));
      else if (!response.ok) setError(t("Form.errors.generic"));
      else router.refresh();
    } catch {
      setError(t("Form.errors.network"));
    }
    setBusy(undefined);
  }

  async function choose(event: ChangeEvent<HTMLInputElement>, path: string) {
    const input = event.currentTarget;
    const file = input.files?.[0];
    if (file) await send(path, "PUT", file);
    input.value = "";
  }

  return (
    <section className="grid gap-4">
      <h2 className="text-2xl">{t("Pictures.heading")}</h2>
      <p className="text-muted-foreground">
        {t("Pictures.hint")} {t("Pictures.clear")}
      </p>
      <ul className="grid gap-3 sm:grid-cols-2">
        {places.map(({ path, what, photo }) => (
          <li key={path} className="flex items-center gap-4 rounded-xl border p-3">
            {photo ? (
              <Photo
                photo={photo}
                alt=""
                sizes="96px"
                className="aspect-square w-24 shrink-0 object-contain"
              />
            ) : (
              <span className="grid aspect-square w-24 shrink-0 place-items-center rounded-lg bg-muted p-2 text-center text-sm text-muted-foreground">
                {t("Pictures.none")}
              </span>
            )}
            <div className="grid min-w-0 gap-2">
              <span className="font-semibold break-words">{what}</span>
              <div className="flex flex-wrap gap-2">
                <label
                  className={cn(
                    buttonVariants({ variant: "outline" }),
                    "cursor-pointer has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ring",
                  )}
                >
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    className="sr-only"
                    aria-label={t(photo ? "Pictures.replaceLabel" : "Pictures.addLabel", { what })}
                    disabled={!!busy}
                    onChange={(event) => choose(event, path)}
                  />
                  {busy === path
                    ? t("Pictures.adding")
                    : t(photo ? "Pictures.replace" : "Pictures.add")}
                </label>
                {photo && (
                  <Button
                    variant="ghost"
                    disabled={!!busy}
                    aria-label={t("Pictures.removeLabel", { what })}
                    onClick={() => send(path, "DELETE")}
                  >
                    {t("Pictures.remove")}
                  </Button>
                )}
              </div>
            </div>
          </li>
        ))}
      </ul>
      <p role="alert" className="font-medium text-destructive empty:hidden">
        {error}
      </p>
    </section>
  );
}
