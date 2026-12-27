"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import { FormField } from "@/components/form-field";
import { LegalLinks } from "@/components/legal-links";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { loginSchema, registerSchema } from "@/lib/validation";
import type messages from "@/messages/en.json";

export type ErrorKey = keyof (typeof messages)["Form"]["errors"];

function useAuthSubmit() {
  const router = useRouter();
  const [error, setError] = useState<ErrorKey>();

  async function submit(
    send: () => Promise<{ data?: { role: string }; response: Response }>,
    rejected: Record<number, ErrorKey>,
  ) {
    setError(undefined);
    try {
      const { data, response } = await send();
      if (data) {
        router.push(data.role === "admin" ? "/admin" : "/dashboard");
      } else {
        const messages: Record<number, ErrorKey> = {
          422: "invalid",
          429: "tooMany",
          ...rejected,
        };
        setError(messages[response.status] ?? "network");
      }
    } catch {
      setError("network");
    }
  }
  return { error, submit };
}

export function useFieldMessage() {
  const t = useTranslations("Form.errors");
  return (key?: string) => key && t(key as ErrorKey);
}

export function FormError({ message }: { message?: string }) {
  return (
    <div role="alert">
      {message && (
        <p className="rounded-lg border border-destructive p-3 font-medium text-destructive">
          {message}
        </p>
      )}
    </div>
  );
}

export function LoginForm() {
  const t = useTranslations();
  const message = useFieldMessage();
  const { error, submit } = useAuthSubmit();
  const { register, handleSubmit, formState } = useForm<z.infer<typeof loginSchema>>({
    resolver: zodResolver(loginSchema),
  });

  return (
    <form
      method="post"
      noValidate
      className="grid gap-5"
      onSubmit={handleSubmit((body) =>
        submit(() => api.POST("/api/v1/auth/login", { body }), { 401: "badLogin" }),
      )}
    >
      <FormError message={message(error)} />
      <FormField
        id="login-email"
        label={t("Form.email")}
        type="email"
        autoComplete="email"
        error={message(formState.errors.email?.message)}
        {...register("email")}
      />
      <FormField
        id="login-password"
        label={t("Form.password")}
        type="password"
        autoComplete="current-password"
        error={message(formState.errors.password?.message)}
        {...register("password")}
      />
      <Button type="submit" disabled={formState.isSubmitting}>
        {formState.isSubmitting ? t("Login.submitting") : t("Login.submit")}
      </Button>
    </form>
  );
}

export function RegisterForm() {
  const t = useTranslations();
  const message = useFieldMessage();
  const { error, submit } = useAuthSubmit();
  const { register, handleSubmit, formState } = useForm<z.infer<typeof registerSchema>>({
    resolver: zodResolver(registerSchema),
  });

  return (
    <form
      method="post"
      noValidate
      className="grid gap-5"
      onSubmit={handleSubmit((body) =>
        submit(() => api.POST("/api/v1/auth/register", { body }), { 409: "emailTaken" }),
      )}
    >
      <FormError message={message(error)} />
      <FormField
        id="register-name"
        label={t("Form.name")}
        autoComplete="name"
        error={message(formState.errors.name?.message)}
        {...register("name")}
      />
      <FormField
        id="register-phone"
        label={t("Form.phone")}
        hint={t("Form.phoneHint")}
        type="tel"
        inputMode="tel"
        autoComplete="tel"
        error={message(formState.errors.phone?.message)}
        {...register("phone")}
      />
      <FormField
        id="register-email"
        label={t("Form.email")}
        type="email"
        autoComplete="email"
        error={message(formState.errors.email?.message)}
        {...register("email")}
      />
      <FormField
        id="register-password"
        label={t("Form.password")}
        hint={t("Form.passwordHint")}
        type="password"
        autoComplete="new-password"
        error={message(formState.errors.password?.message)}
        {...register("password")}
      />
      <p className="text-sm text-muted-foreground">{t("Form.purpose")}</p>
      <LegalLinks sentence="signUp" />
      <Button type="submit" disabled={formState.isSubmitting}>
        {formState.isSubmitting ? t("Register.submitting") : t("Register.submit")}
      </Button>
    </form>
  );
}
