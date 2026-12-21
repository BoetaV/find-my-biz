"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { FormField } from "@/components/form-field";
import { SelectField } from "@/components/select-field";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import {
  CONSENTS,
  PROSPECT_SOURCES,
  prospectSchema,
  type ProspectValues,
  STAGES,
} from "@/lib/lead-forms";
import { useFieldError } from "@/lib/use-field-error";
import { useReady } from "@/lib/use-ready";
import { useSend } from "@/lib/use-send";

type Prospect = components["schemas"]["ProspectOut"];
type Option = { slug: string; name: string };

function startValues(prospect?: Prospect): ProspectValues {
  if (prospect) {
    return {
      ...prospect,
      trade: prospect.trade.slug,
      town: prospect.town.slug,
      next_action_on: prospect.next_action_on ?? "",
    };
  }
  return {
    business_name: "",
    trade: "",
    town: "",
    contact_name: "",
    phone: "",
    source: "referral",
    found_on: "",
    consent: "unknown",
    consent_note: "",
    next_action_on: "",
    notes: "",
    is_busy: false,
    no_online_booking: false,
    stage: "identified",
  };
}

type Props = { prospect?: Prospect; trades: Option[]; towns: Option[] };

export function ProspectForm({ prospect, trades, towns }: Props) {
  const t = useTranslations("Prospects");
  const tf = useTranslations("Form");
  const router = useRouter();
  const ready = useReady();
  const errorText = useFieldError();
  const { busy, failure, send } = useSend();
  const [removing, setRemoving] = useState(false);
  const { register, handleSubmit, reset, formState } = useForm<ProspectValues>({
    resolver: zodResolver(prospectSchema),
    defaultValues: startValues(prospect),
  });
  const { errors } = formState;
  const id = (field: string) => `${prospect?.id ?? "new"}-${field}`;
  const choices = (options: Option[]) =>
    [["", t("choose")], ...options.map(({ slug, name }) => [slug, name] as const)] as const;

  async function save(values: ProspectValues) {
    // The schema drops everything the form does not own, such as the score.
    const body = { ...values, next_action_on: values.next_action_on || null };
    const ok = await send(() =>
      prospect
        ? api.PUT("/api/v1/admin/prospects/{prospect_id}", {
            params: { path: { prospect_id: prospect.id } },
            body,
          })
        : api.POST("/api/v1/admin/prospects", { body }),
    );
    if (!ok) return;
    if (!prospect) reset();
    router.refresh();
  }

  async function remove(prospect_id: string) {
    const params = { path: { prospect_id } };
    if (await send(() => api.DELETE("/api/v1/admin/prospects/{prospect_id}", { params }))) {
      router.refresh();
    }
  }

  return (
    <form method="post" noValidate onSubmit={handleSubmit(save)}>
      <fieldset disabled={!ready} className="grid gap-4 pb-4 sm:grid-cols-2 min-w-0">
        <FormField
          id={id("name")}
          label={t("businessName")}
          error={errorText(errors.business_name)}
          {...register("business_name")}
        />
        <FormField
          id={id("phone")}
          label={t("phone")}
          type="tel"
          inputMode="tel"
          error={errorText(errors.phone)}
          {...register("phone")}
        />
        <SelectField
          id={id("trade")}
          label={t("trade")}
          options={choices(trades)}
          error={errorText(errors.trade)}
          {...register("trade")}
        />
        <SelectField
          id={id("town")}
          label={t("town")}
          options={choices(towns)}
          error={errorText(errors.town)}
          {...register("town")}
        />
        <FormField
          id={id("contact")}
          label={t("contact")}
          error={errorText(errors.contact_name)}
          {...register("contact_name")}
        />
        <SelectField
          id={id("source")}
          label={t("source")}
          options={PROSPECT_SOURCES.map((source) => [source, t(`sources.${source}`)] as const)}
          {...register("source")}
        />
        <FormField
          id={id("found")}
          label={t("foundOn")}
          type="date"
          error={errorText(errors.found_on)}
          {...register("found_on")}
        />
        <SelectField
          id={id("stage")}
          label={t("stage")}
          options={STAGES.map((stage) => [stage, t(`stages.${stage}`)] as const)}
          {...register("stage")}
        />
        <FormField
          id={id("next")}
          label={t("nextStep")}
          type="date"
          error={errorText(errors.next_action_on)}
          {...register("next_action_on")}
        />
        <SelectField
          id={id("consent")}
          label={t("consent")}
          options={CONSENTS.map((consent) => [consent, t(`consents.${consent}`)] as const)}
          {...register("consent")}
        />
        <div className="sm:col-span-2">
          <FormField
            id={id("consent-note")}
            label={t("consentNote")}
            hint={t("consentHint")}
            error={errorText(errors.consent_note)}
            {...register("consent_note")}
          />
        </div>
        {(["is_busy", "no_online_booking"] as const).map((field) => (
          <label key={field} className="flex min-h-11 items-center gap-3">
            <input
              type="checkbox"
              className="size-5 shrink-0 accent-primary"
              {...register(field)}
            />
            {t(field)}
          </label>
        ))}
        <div className="grid gap-2 sm:col-span-2">
          <Label htmlFor={id("notes")} className="text-base">
            {t("notes")}
          </Label>
          <textarea
            id={id("notes")}
            rows={3}
            maxLength={1000}
            className="w-full rounded-lg border border-input p-3 text-base"
            {...register("notes")}
          />
        </div>
        <p role="alert" className="font-medium text-destructive empty:hidden sm:col-span-2">
          {failure ?? (Object.keys(errors).length > 0 ? tf("errors.invalid") : undefined)}
        </p>
        <div className="flex flex-wrap gap-2 sm:col-span-2">
          <Button type="submit" disabled={busy}>
            {prospect ? t("save") : t("add")}
          </Button>
          {prospect &&
            (removing ? (
              <Button variant="destructive" disabled={busy} onClick={() => remove(prospect.id)}>
                {t("removeSure")}
              </Button>
            ) : (
              <Button variant="outline" disabled={busy} onClick={() => setRemoving(true)}>
                {t("remove")}
              </Button>
            ))}
        </div>
      </fieldset>
    </form>
  );
}
