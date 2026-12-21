"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { type ChangeEvent, useState } from "react";
import { Photo } from "@/components/photo";
import { Button, buttonVariants } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { resizePhoto } from "@/lib/resize-photo";
import { cn } from "@/lib/utils";

const MAX_PHOTOS = 10;

export function PhotoManager({ photos }: { photos: components["schemas"]["PhotoOut"][] }) {
  const t = useTranslations();
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  async function run(action: () => Promise<Response>) {
    setBusy(true);
    setError(undefined);
    try {
      const response = await action();
      if (response.status === 413) setError(t("Photos.tooLarge"));
      else if (response.status === 409) setError(t("Photos.failed"));
      else if (!response.ok) setError(t("Form.errors.generic"));
      else router.refresh();
    } catch {
      setError(t("Form.errors.network"));
    }
    setBusy(false);
  }

  async function add(event: ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget;
    const file = input.files?.[0];
    if (!file) return;
    await run(async () =>
      fetch("/api/v1/owner/photos", { method: "POST", body: await resizePhoto(file) }),
    );
    input.value = "";
  }

  const remove = (photo_id: string) =>
    run(async () => {
      const path = { photo_id };
      return (await api.DELETE("/api/v1/owner/photos/{photo_id}", { params: { path } })).response;
    });

  return (
    <section className="grid gap-4">
      <h2 className="text-2xl">{t("Photos.heading")}</h2>
      <p className="text-muted-foreground">{t("Photos.hint", { max: MAX_PHOTOS })}</p>
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {photos.map((photo, index) => (
          <li key={photo.id} className="grid gap-2">
            <Photo
              photo={photo}
              alt=""
              sizes="(min-width: 640px) 240px, 50vw"
              className="aspect-square w-full rounded-lg object-cover"
            />
            <Button
              variant="outline"
              disabled={busy}
              aria-label={t("Photos.remove", { number: index + 1 })}
              onClick={() => remove(photo.id)}
            >
              {t("Photos.removeShort")}
            </Button>
          </li>
        ))}
      </ul>
      <p role="alert" className="font-medium text-destructive">
        {error}
      </p>
      {photos.length < MAX_PHOTOS && (
        <label
          className={cn(
            buttonVariants({ variant: "outline" }),
            "cursor-pointer justify-self-start has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ring",
          )}
        >
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="sr-only"
            disabled={busy}
            onChange={add}
          />
          {busy ? t("Photos.adding") : t("Photos.add")}
        </label>
      )}
    </section>
  );
}
