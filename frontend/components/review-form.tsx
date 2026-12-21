"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { TextField } from "@/components/text-field";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { useReady } from "@/lib/use-ready";
import { useSend } from "@/lib/use-send";

type Props = {
  token: string;
  /** The name that is shown in public. */
  name: string;
  review: components["schemas"]["OwnReviewOut"] | null;
};

const RATINGS = [5, 4, 3, 2, 1] as const;

export function ReviewForm({ token, name, review }: Props) {
  const t = useTranslations("ReviewForm");
  const router = useRouter();
  const ready = useReady();
  const { busy, failure, send } = useSend();
  const [open, setOpen] = useState(!review);
  const [rating, setRating] = useState<number | undefined>(review?.rating);
  const [text, setText] = useState(review?.text ?? "");
  const [missing, setMissing] = useState(false);

  async function save() {
    setMissing(!rating);
    if (!rating) return;
    const ok = await send(() =>
      api.POST("/api/v1/bookings/review", { body: { token, rating, text } }),
    );
    if (ok) {
      setOpen(false);
      router.refresh();
    }
  }

  async function remove() {
    if (await send(() => api.POST("/api/v1/bookings/review/remove", { body: { token } }))) {
      setRating(undefined);
      setText("");
      setOpen(true);
      router.refresh();
    }
  }

  const alert = (
    <p role="alert" className="font-medium text-destructive empty:hidden">
      {failure}
    </p>
  );
  if (!open) {
    return (
      <div className="grid gap-3">
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" disabled={busy || !ready} onClick={() => setOpen(true)}>
            {t("change")}
          </Button>
          <Button variant="outline" disabled={busy || !ready} onClick={remove}>
            {t("remove")}
          </Button>
        </div>
        {alert}
      </div>
    );
  }
  return (
    <div className="grid gap-4">
      <fieldset className="grid gap-1" aria-describedby={missing ? "rating-error" : undefined}>
        <legend className="mb-2 font-medium">{t("rating")}</legend>
        {RATINGS.map((number) => (
          <label key={number} className="flex min-h-11 items-center gap-3">
            <input
              type="radio"
              name="rating"
              value={number}
              checked={rating === number}
              onChange={() => setRating(number)}
              className="size-5 accent-primary"
            />
            {t(`ratings.${number}`)}
          </label>
        ))}
        {missing && (
          <p id="rating-error" role="alert" className="text-sm font-medium text-destructive">
            {t("choose")}
          </p>
        )}
      </fieldset>
      <TextField
        id="review"
        label={t("text")}
        hint={t("textHint")}
        maxLength={600}
        value={text}
        onChange={(event) => setText(event.target.value)}
      />
      <p>{t("public", { name })}</p>
      {review?.reply && <p>{t("replyGoes")}</p>}
      {alert}
      <Button disabled={busy || !ready} onClick={save} className="justify-self-start">
        {t("save")}
      </Button>
    </div>
  );
}
