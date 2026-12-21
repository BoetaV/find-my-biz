"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { FormField } from "@/components/form-field";
import { SelectField } from "@/components/select-field";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import { parseRand } from "@/lib/format";
import { campaignSchema, type CampaignValues, CHANNELS } from "@/lib/lead-forms";
import { useFieldError } from "@/lib/use-field-error";
import { useReady } from "@/lib/use-ready";
import { useSend } from "@/lib/use-send";

export function CampaignForm({ businesses }: { businesses: { id: string; name: string }[] }) {
  const t = useTranslations("Campaigns");
  const ts = useTranslations("Source");
  const router = useRouter();
  const ready = useReady();
  const errorText = useFieldError();
  const { busy, failure, send } = useSend();
  const { register, handleSubmit, reset, formState } = useForm<CampaignValues>({
    resolver: zodResolver(campaignSchema),
    defaultValues: {
      business_id: "",
      name: "",
      channel: "facebook",
      starts_on: "",
      ends_on: "",
      budget: "",
    },
  });
  const { errors } = formState;

  async function create({ budget, ...values }: CampaignValues) {
    const body = { ...values, budget_cents: parseRand(budget) ?? 0 };
    if (await send(() => api.POST("/api/v1/admin/campaigns", { body }))) {
      reset();
      router.refresh();
    }
  }

  return (
    <form method="post" noValidate onSubmit={handleSubmit(create)}>
      <fieldset disabled={!ready} className="grid gap-4 pb-4 sm:grid-cols-2 min-w-0">
        <SelectField
          id="campaign-business"
          label={t("business")}
          options={[["", t("choose")], ...businesses.map(({ id, name }) => [id, name] as const)]}
          error={errorText(errors.business_id)}
          {...register("business_id")}
        />
        <FormField
          id="campaign-name"
          label={t("name")}
          hint={t("nameHint")}
          error={errorText(errors.name)}
          {...register("name")}
        />
        <SelectField
          id="campaign-channel"
          label={t("channel")}
          options={CHANNELS.map((channel) => [channel, ts(channel)] as const)}
          {...register("channel")}
        />
        <FormField
          id="campaign-budget"
          label={t("budget")}
          inputMode="decimal"
          error={errorText(errors.budget)}
          {...register("budget")}
        />
        <FormField
          id="campaign-start"
          label={t("starts")}
          type="date"
          error={errorText(errors.starts_on)}
          {...register("starts_on")}
        />
        <FormField
          id="campaign-end"
          label={t("ends")}
          type="date"
          error={errorText(errors.ends_on)}
          {...register("ends_on")}
        />
        <p role="alert" className="font-medium text-destructive empty:hidden sm:col-span-2">
          {failure}
        </p>
        <Button type="submit" disabled={busy} className="sm:col-span-2 sm:justify-self-start">
          {t("create")}
        </Button>
      </fieldset>
    </form>
  );
}
