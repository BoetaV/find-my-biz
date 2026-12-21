"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { useForm, useWatch } from "react-hook-form";
import { FormField } from "@/components/form-field";
import { SelectField } from "@/components/select-field";
import { TextField } from "@/components/text-field";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { centsToInput, parseRand } from "@/lib/format";
import { campaignSchema, type CampaignValues, CHANNELS, KINDS, THEMES } from "@/lib/lead-forms";
import { useFieldError } from "@/lib/use-field-error";
import { useReady } from "@/lib/use-ready";
import { useSend } from "@/lib/use-send";

type Props = {
  businesses: { id: string; name: string }[];
  /** Given when changing one. Its business and code never change. */
  campaign?: components["schemas"]["CampaignOut"];
  photos?: components["schemas"]["PhotoOut"][];
};

export function CampaignForm({ businesses, campaign, photos = [] }: Props) {
  const t = useTranslations("Campaigns");
  const ts = useTranslations("Source");
  const router = useRouter();
  const ready = useReady();
  const errorText = useFieldError();
  const { busy, failure, send } = useSend();
  const { control, register, handleSubmit, formState } = useForm<CampaignValues>({
    resolver: zodResolver(campaignSchema),
    defaultValues: {
      business_id: campaign?.business_id ?? "",
      name: campaign?.name ?? "",
      kind: campaign?.kind ?? "ad",
      channel: campaign?.channel ?? "facebook",
      theme: campaign?.theme ?? "problem",
      message: campaign?.message ?? "",
      photo_id: campaign?.photo?.id ?? "",
      starts_on: campaign?.starts_on ?? "",
      ends_on: campaign?.ends_on ?? "",
      budget: campaign?.budget_cents ? centsToInput(campaign.budget_cents) : "",
    },
  });
  const isPost = useWatch({ control, name: "kind" }) === "post";
  const { errors } = formState;

  async function save({ budget, business_id, photo_id, ...values }: CampaignValues) {
    const body = {
      ...values,
      photo_id: photo_id || null,
      budget_cents: isPost ? 0 : (parseRand(budget) ?? 0),
    };
    let id = campaign?.id;
    const ok = await send(async () => {
      if (id) {
        const params = { path: { campaign_id: id } };
        return api.PUT("/api/v1/admin/campaigns/{campaign_id}", { params, body });
      }
      const result = await api.POST("/api/v1/admin/campaigns", { body: { ...body, business_id } });
      id = result.data?.id;
      return result;
    });
    if (!ok) return;
    if (campaign) router.refresh();
    else router.push(`/admin/campaigns/${id}`);
  }

  return (
    <form method="post" noValidate onSubmit={handleSubmit(save)}>
      <fieldset disabled={!ready} className="grid min-w-0 gap-4 pb-4 sm:grid-cols-2">
        {!campaign && (
          <SelectField
            id="campaign-business"
            label={t("business")}
            options={[["", t("choose")], ...businesses.map(({ id, name }) => [id, name] as const)]}
            error={errorText(errors.business_id)}
            {...register("business_id")}
          />
        )}
        <FormField
          id="campaign-name"
          label={t("name")}
          hint={t("nameHint")}
          error={errorText(errors.name)}
          {...register("name")}
        />
        <SelectField
          id="campaign-kind"
          label={t("kind")}
          options={KINDS.map((kind) => [kind, t(`kinds.${kind}`)] as const)}
          {...register("kind")}
        />
        <SelectField
          id="campaign-channel"
          label={t("channel")}
          options={CHANNELS.map((channel) => [channel, ts(channel)] as const)}
          {...register("channel")}
        />
        <SelectField
          id="campaign-theme"
          label={t("theme")}
          options={THEMES.map((theme) => [theme, t(`themes.${theme}`)] as const)}
          {...register("theme")}
        />
        {!isPost && (
          <FormField
            id="campaign-budget"
            label={t("budget")}
            inputMode="decimal"
            error={errorText(errors.budget)}
            {...register("budget")}
          />
        )}
        <div className="sm:col-span-2">
          <TextField
            id="campaign-message"
            label={t("message")}
            hint={t("messageHint")}
            maxLength={600}
            rows={4}
            error={errorText(errors.message)}
            {...register("message")}
          />
        </div>
        {photos.length > 0 && (
          <SelectField
            id="campaign-photo"
            label={t("photo")}
            options={[
              ["", t("noPhoto")],
              ...photos.map(({ id }, i) => [id, t("photoNumber", { number: i + 1 })] as const),
            ]}
            {...register("photo_id")}
          />
        )}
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
          {campaign ? t("saveEdit") : t("create")}
        </Button>
      </fieldset>
    </form>
  );
}
