"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { FormField } from "@/components/form-field";
import { SelectField } from "@/components/select-field";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { LEAD_SOURCES, leadSchema, type LeadValues } from "@/lib/lead-forms";
import { useFieldError } from "@/lib/use-field-error";
import { useReady } from "@/lib/use-ready";
import { useSend } from "@/lib/use-send";

export function LeadForm() {
  const t = useTranslations("Leads");
  const ts = useTranslations("Source");
  const tf = useTranslations("Form");
  const router = useRouter();
  const ready = useReady();
  const errorText = useFieldError();
  const { busy, failure, send } = useSend();
  const { register, handleSubmit, reset, formState } = useForm<LeadValues>({
    resolver: zodResolver(leadSchema),
    defaultValues: { name: "", phone: "", source: "whatsapp", wants: "", code: "" },
  });
  const { errors } = formState;

  async function add({ code, ...values }: LeadValues) {
    const body = { ...values, code: code || null };
    if (await send(() => api.POST("/api/v1/owner/leads", { body }))) {
      reset();
      router.refresh();
    }
  }

  return (
    <form method="post" noValidate onSubmit={handleSubmit(add)}>
      <fieldset disabled={!ready} className="grid gap-4 pb-4 sm:grid-cols-2 min-w-0">
        <FormField
          id="lead-name"
          label={t("name")}
          error={errorText(errors.name)}
          {...register("name")}
        />
        <FormField
          id="lead-phone"
          label={tf("phone")}
          type="tel"
          inputMode="tel"
          error={errorText(errors.phone)}
          {...register("phone")}
        />
        <SelectField
          id="lead-source"
          label={t("source")}
          options={LEAD_SOURCES.map((source) => [source, ts(source)] as const)}
          {...register("source")}
        />
        <FormField
          id="lead-wants"
          label={t("wants")}
          error={errorText(errors.wants)}
          {...register("wants")}
        />
        <FormField
          id="lead-code"
          label={t("code")}
          hint={t("codeHint")}
          autoCapitalize="characters"
          autoComplete="off"
          error={errorText(errors.code)}
          {...register("code")}
        />
        <p role="alert" className="font-medium text-destructive empty:hidden sm:col-span-2">
          {failure}
        </p>
        <Button type="submit" disabled={busy} className="sm:col-span-2 sm:justify-self-start">
          {t("add")}
        </Button>
      </fieldset>
    </form>
  );
}
