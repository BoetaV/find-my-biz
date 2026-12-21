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

const REASONS = ["abuse", "personal_details", "fake"] as const;

const Failure = ({ text }: { text?: string }) => (
  <p role="alert" className="font-medium text-destructive empty:hidden">
    {text}
  </p>
);

/** Answer a review in public, or ask us to look at it. */
export function OwnerReviewTools({ review }: { review: components["schemas"]["OwnerReviewOut"] }) {
  const t = useTranslations("Reviews");
  const te = useTranslations("Fields.errors");
  const router = useRouter();
  const ready = useReady();
  const { busy, failure, send } = useSend();
  const [task, setTask] = useState<"reply" | "report">();
  const [text, setText] = useState("");
  const [wrong, setWrong] = useState(false);
  const path = { review_id: review.id };
  const { written_at } = review;

  function start(next: "reply" | "report") {
    setText(next === "reply" ? (review.reply ?? "") : "");
    setWrong(false);
    setTask(next);
  }

  async function save(words = text.trim()) {
    const short = task === "report" ? words.length < 3 : words.length < 1 && !review.reply;
    setWrong(short);
    if (short) return;
    const ok = await send(() =>
      task === "report"
        ? api.POST("/api/v1/owner/reviews/{review_id}/report", {
            params: { path },
            body: { written_at, reason: words },
          })
        : api.POST("/api/v1/owner/reviews/{review_id}/reply", {
            params: { path },
            body: { written_at, reply: words },
          }),
    );
    if (ok) {
      setTask(undefined);
      router.refresh();
    }
  }

  if (!task) {
    return (
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" disabled={!ready} onClick={() => start("reply")}>
          {review.reply ? t("changeReply") : t("reply")}
        </Button>
        {!review.report && !review.checked_at && (
          <Button variant="outline" disabled={!ready} onClick={() => start("report")}>
            {t("report")}
          </Button>
        )}
      </div>
    );
  }
  return (
    <div className="grid gap-3">
      <TextField
        id={`${task}-${review.id}`}
        label={t(`${task}Label`)}
        hint={t(`${task}Hint`)}
        maxLength={task === "reply" ? 500 : 300}
        value={text}
        onChange={(event) => setText(event.target.value)}
        error={wrong ? te("sentence") : undefined}
      />
      <Failure text={failure} />
      <div className="flex flex-wrap gap-2">
        <Button disabled={busy} onClick={() => save()}>
          {t(`${task}Send`)}
        </Button>
        <Button variant="outline" disabled={busy} onClick={() => setTask(undefined)}>
          {t("stop")}
        </Button>
      </div>
    </div>
  );
}

/** Keep, hide or put back a review. The reasons are fixed: a low rating is not one. */
export function AdminReviewTools({ review }: { review: components["schemas"]["AdminReviewOut"] }) {
  const t = useTranslations("AdminReviews");
  const router = useRouter();
  const ready = useReady();
  const { busy, failure, send } = useSend();
  const path = { review_id: review.id };
  const { written_at } = review;

  async function act(request: Parameters<typeof send>[0]) {
    if (await send(request)) router.refresh();
  }
  const decide = (hidden_for: (typeof REASONS)[number] | null) =>
    act(() =>
      api.POST("/api/v1/admin/reviews/{review_id}/decision", {
        params: { path },
        body: { written_at, hidden_for },
      }),
    );

  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap gap-2">
        {review.hidden_for ? (
          <Button variant="outline" disabled={busy || !ready} onClick={() => decide(null)}>
            {t("restore")}
          </Button>
        ) : (
          <>
            {review.report && !review.checked_at && (
              <Button disabled={busy || !ready} onClick={() => decide(null)}>
                {t("keep")}
              </Button>
            )}
            {REASONS.map((reason) => (
              <Button
                key={reason}
                variant="outline"
                disabled={busy || !ready}
                onClick={() => decide(reason)}
              >
                {t(`hide.${reason}`)}
              </Button>
            ))}
          </>
        )}
        {review.reply && (
          <Button
            variant="outline"
            disabled={busy || !ready}
            onClick={() =>
              act(() =>
                api.POST("/api/v1/admin/reviews/{review_id}/remove-reply", {
                  params: { path },
                  body: { written_at },
                }),
              )
            }
          >
            {t("removeReply")}
          </Button>
        )}
      </div>
      <Failure text={failure} />
    </div>
  );
}
