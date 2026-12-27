"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { type ErrorKey, FormError, useFieldMessage } from "@/components/auth-form";
import { FormField } from "@/components/form-field";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { Link } from "@/lib/navigation";
import { forgotPasswordSchema, resetPasswordSchema } from "@/lib/validation";

const LINK = "inline-flex min-h-11 items-center justify-self-start text-primary underline";

/** Sends the form. The page changes only after the answer, so errors keep what was typed. */
function usePasswordSubmit() {
  const [error, setError] = useState<ErrorKey>();
  const [done, setDone] = useState(false);

  async function submit(send: () => Promise<{ response: Response }>) {
    setError(undefined);
    try {
      const { response } = await send();
      if (response.ok) return setDone(true);
      const known: Record<number, ErrorKey> = { 410: "badLink", 422: "invalid", 429: "tooMany" };
      setError(known[response.status] ?? "network");
    } catch {
      setError("network");
    }
  }
  return { error, done, submit };
}

export function ForgotPasswordForm() {
  const t = useTranslations();
  const message = useFieldMessage();
  const { error, done, submit } = usePasswordSubmit();
  const { register, handleSubmit, formState } = useForm<z.infer<typeof forgotPasswordSchema>>({
    resolver: zodResolver(forgotPasswordSchema),
  });

  return (
    <>
      <h1 className="text-3xl">{t(done ? "ForgotPassword.sent" : "ForgotPassword.heading")}</h1>
      <p role="status">{t(done ? "ForgotPassword.sentText" : "ForgotPassword.intro")}</p>
      {!done && (
        <form
          method="post"
          noValidate
          className="grid gap-5"
          onSubmit={handleSubmit((body) =>
            submit(() => api.POST("/api/v1/auth/forgot-password", { body })),
          )}
        >
          <FormError message={message(error)} />
          <FormField
            id="forgot-email"
            label={t("Form.email")}
            type="email"
            autoComplete="email"
            error={message(formState.errors.email?.message)}
            {...register("email")}
          />
          <Button type="submit" disabled={formState.isSubmitting}>
            {t(formState.isSubmitting ? "ForgotPassword.submitting" : "ForgotPassword.submit")}
          </Button>
        </form>
      )}
      <Link href="/login" className={LINK}>
        {t("ForgotPassword.back")}
      </Link>
    </>
  );
}

export function ResetPasswordForm() {
  const t = useTranslations();
  const message = useFieldMessage();
  const { error, done, submit } = usePasswordSubmit();
  const { register, handleSubmit, formState } = useForm<z.infer<typeof resetPasswordSchema>>({
    resolver: zodResolver(resetPasswordSchema),
  });

  if (done) {
    return (
      <>
        <h1 className="text-3xl">{t("ResetPassword.done")}</h1>
        <p role="status">{t("ResetPassword.doneText")}</p>
        <Link href="/login" className={LINK}>
          {t("ResetPassword.login")}
        </Link>
      </>
    );
  }
  return (
    <>
      <h1 className="text-3xl">{t("ResetPassword.heading")}</h1>
      <form
        method="post"
        noValidate
        className="grid gap-5"
        onSubmit={handleSubmit(({ password }) =>
          submit(() =>
            // The part after the # never reaches a server by itself.
            api.POST("/api/v1/auth/reset-password", {
              body: { password, token: window.location.hash.slice(1).padEnd(20, "-") },
            }),
          ),
        )}
      >
        <FormError message={message(error)} />
        <FormField
          id="reset-password"
          label={t("Form.newPassword")}
          hint={t("Form.passwordHint")}
          type="password"
          autoComplete="new-password"
          error={message(formState.errors.password?.message)}
          {...register("password")}
        />
        <Button type="submit" disabled={formState.isSubmitting}>
          {t(formState.isSubmitting ? "ResetPassword.submitting" : "ResetPassword.submit")}
        </Button>
      </form>
      <Link href="/forgot-password" className={LINK}>
        {t("ResetPassword.again")}
      </Link>
    </>
  );
}
