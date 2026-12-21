"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { type ReactNode, useState } from "react";
import { useFieldArray, useForm, useWatch } from "react-hook-form";
import { FormField } from "@/components/form-field";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import {
  DURATIONS,
  emptyService,
  profileSchema,
  type ProfileValues,
  REGISTRATION_TYPES,
  toFormValues,
  toRequestBody,
} from "@/lib/profile-form";
import { useReady } from "@/lib/use-ready";
import { WEEKDAYS } from "@/lib/weekdays";
import type messages from "@/messages/en.json";

type ErrorKey = keyof (typeof messages)["ProfileForm"]["errors"];
type Option = { slug: string; name: string };
type Group = { name: string; options: Option[] };

type Props = {
  business: components["schemas"]["OwnBusinessOut"] | null;
  tradeGroups: Group[];
  areaGroups: Group[];
};

const selectClass = "h-11 w-full rounded-lg border border-input bg-background px-3 text-base";

function Section({
  title,
  hint,
  error,
  children,
}: {
  title: string;
  hint?: string;
  error?: string;
  children: ReactNode;
}) {
  return (
    <fieldset className="grid min-w-0 gap-4 border-t pt-6">
      <legend className="float-left font-heading text-2xl font-bold">{title}</legend>
      {hint && <p className="text-muted-foreground">{hint}</p>}
      {error && <p className="font-medium text-destructive">{error}</p>}
      {children}
    </fieldset>
  );
}

export function ProfileForm({ business, tradeGroups, areaGroups }: Props) {
  const t = useTranslations();
  const tf = useTranslations("ProfileForm");
  const router = useRouter();
  const ready = useReady();
  const [failure, setFailure] = useState<string>();
  const [saved] = useState(() => toFormValues(business));
  const { control, register, handleSubmit, formState } = useForm<ProfileValues>({
    resolver: zodResolver(profileSchema),
    defaultValues: saved,
  });
  const services = useFieldArray({ control, name: "services", keyName: "key" });
  const watched = useWatch({
    control,
    name: ["services", "hours", "trades", "areas"],
  });
  const { errors, isSubmitting } = formState;
  // Saved lengths that are not in the list stay available.
  const lengthOptions = [
    ...new Set([...DURATIONS, ...saved.services.map(({ duration }) => Number(duration))]),
  ].sort((a, b) => a - b);
  const message = (key?: string) => key && tf(`errors.${key as ErrorKey}`);

  async function save(values: ProfileValues) {
    setFailure(undefined);
    try {
      const { data, error } = await api.PUT("/api/v1/owner/business", {
        body: toRequestBody(values),
      });
      if (!data) {
        const detail: unknown = (error as { detail?: unknown } | undefined)?.detail;
        setFailure(typeof detail === "string" ? detail : t("Form.errors.invalid"));
        return;
      }
      router.push("/dashboard");
    } catch {
      setFailure(t("Form.errors.network"));
    }
  }

  const countChosen = (field: "trades" | "areas", group: Group) => {
    const chosen = field === "trades" ? watched[2] : watched[3];
    return group.options.filter(({ slug }) => chosen.includes(slug)).length;
  };

  const checkboxes = (field: "trades" | "areas", groups: Group[]) =>
    groups.map((group) => (
      // Closed groups keep the form short on a phone. Groups with a saved choice start open.
      <details
        key={group.name}
        open={group.options.some(({ slug }) => saved[field].includes(slug))}
        className="rounded-lg border px-4"
      >
        <summary className="flex min-h-11 cursor-pointer items-center justify-between gap-3 font-semibold">
          {group.name}
          <span className="font-normal text-muted-foreground">
            {tf("chosen", { count: countChosen(field, group) })}
          </span>
        </summary>
        <div className="grid gap-x-4 pb-2 sm:grid-cols-2 md:grid-cols-3">
          {group.options.map((option) => (
            <label key={option.slug} className="flex min-h-11 items-center gap-3">
              <input
                type="checkbox"
                value={option.slug}
                className="size-5 shrink-0 accent-primary"
                {...register(field)}
              />
              {option.name}
            </label>
          ))}
        </div>
      </details>
    ));

  return (
    <form method="post" noValidate onSubmit={handleSubmit(save)}>
      <fieldset disabled={!ready} className="grid min-w-0 gap-8">
        <p>{tf("public")}</p>

        <Section title={tf("basics")}>
          <FormField
            id="name"
            label={tf("name")}
            hint={business?.name_locked ? tf("nameLocked") : undefined}
            readOnly={business?.name_locked}
            error={message(errors.name?.message)}
            {...register("name")}
          />
          <FormField
            id="whatsapp"
            label={tf("whatsapp")}
            hint={t("Form.phoneHint")}
            type="tel"
            inputMode="tel"
            autoComplete="tel"
            error={message(errors.whatsapp_phone?.message)}
            {...register("whatsapp_phone")}
          />
          <div className="grid gap-2">
            <Label htmlFor="description" className="text-base">
              {tf("description")}
            </Label>
            <p id="description-hint" className="text-sm text-muted-foreground">
              {tf("descriptionHint")}
            </p>
            <textarea
              id="description"
              rows={4}
              aria-describedby="description-hint"
              aria-invalid={!!errors.description}
              className="w-full rounded-lg border border-input p-3 text-base"
              {...register("description")}
            />
            {errors.description && (
              <p className="text-sm font-medium text-destructive">
                {message(errors.description.message)}
              </p>
            )}
          </div>
        </Section>

        <Section
          title={tf("trades")}
          hint={tf("tradesHint")}
          error={message(errors.trades?.message)}
        >
          {checkboxes("trades", tradeGroups)}
        </Section>

        <Section title={tf("areas")} hint={tf("areasHint")} error={message(errors.areas?.message)}>
          {checkboxes("areas", areaGroups)}
        </Section>

        <Section title={tf("services")} hint={tf("servicesHint")}>
          {services.fields.map((field, index) => {
            const problems = errors.services?.[index];
            return (
              <div
                key={field.key}
                role="group"
                aria-label={tf("service", { number: index + 1 })}
                className="grid gap-4 rounded-xl border p-4 sm:grid-cols-2"
              >
                <div className="sm:col-span-2">
                  <FormField
                    id={`service-${index}-name`}
                    label={tf("serviceName")}
                    error={message(problems?.name?.message)}
                    {...register(`services.${index}.name`)}
                  />
                </div>
                <div className="grid content-start gap-2">
                  <Label htmlFor={`service-${index}-type`} className="text-base">
                    {tf("priceType")}
                  </Label>
                  <select
                    id={`service-${index}-type`}
                    className={selectClass}
                    {...register(`services.${index}.price_type`)}
                  >
                    <option value="from">{tf("from")}</option>
                    <option value="fixed">{tf("fixed")}</option>
                    <option value="quote">{tf("quote")}</option>
                  </select>
                </div>
                {watched[0][index]?.price_type !== "quote" && (
                  <FormField
                    id={`service-${index}-price`}
                    label={tf("price")}
                    inputMode="decimal"
                    error={message(problems?.price?.message)}
                    {...register(`services.${index}.price`)}
                  />
                )}
                <div className="grid content-start gap-2">
                  <Label htmlFor={`service-${index}-duration`} className="text-base">
                    {tf("duration")}
                  </Label>
                  <select
                    id={`service-${index}-duration`}
                    aria-describedby={`service-${index}-duration-hint`}
                    className={selectClass}
                    {...register(`services.${index}.duration`)}
                  >
                    {lengthOptions.map((minutes) => (
                      <option key={minutes} value={minutes}>
                        {tf("length", {
                          hours: Math.floor(minutes / 60),
                          minutes: minutes % 60,
                        })}
                      </option>
                    ))}
                  </select>
                  <p
                    id={`service-${index}-duration-hint`}
                    className="text-sm text-muted-foreground"
                  >
                    {tf("durationHint")}
                  </p>
                </div>
                <FormField
                  id={`service-${index}-callout`}
                  label={tf("callout")}
                  inputMode="decimal"
                  error={message(problems?.callout?.message)}
                  {...register(`services.${index}.callout`)}
                />
                <Button
                  variant="outline"
                  className="self-end justify-self-start"
                  aria-label={tf("removeService", { number: index + 1 })}
                  onClick={() => services.remove(index)}
                >
                  {tf("remove")}
                </Button>
              </div>
            );
          })}
          {services.fields.length < 20 && (
            <Button
              variant="outline"
              className="justify-self-start"
              onClick={() => services.append(emptyService)}
            >
              {tf("addService")}
            </Button>
          )}
        </Section>

        <Section title={tf("atOnceTitle")}>
          <FormField
            id="at-once"
            label={tf("atOnce")}
            hint={tf("atOnceHint")}
            inputMode="numeric"
            error={message(errors.at_once?.message)}
            {...register("at_once")}
          />
        </Section>

        <Section title={tf("hours")}>
          {WEEKDAYS.map((key, index) => {
            const day = t(`Days.${key}`);
            const problem = errors.hours?.[index]?.closes?.message;
            return (
              <div key={key} className="flex min-h-11 flex-wrap items-center gap-3">
                <label className="flex min-h-11 w-36 items-center gap-3">
                  <input
                    type="checkbox"
                    aria-label={tf("open", { day })}
                    className="size-5 accent-primary"
                    {...register(`hours.${index}.open`)}
                  />
                  {day}
                </label>
                {watched[1][index]?.open ? (
                  <div className="flex items-center gap-2">
                    <input
                      type="time"
                      aria-label={tf("opens", { day })}
                      className="h-11 rounded-lg border border-input px-2"
                      {...register(`hours.${index}.opens`)}
                    />
                    –
                    <input
                      type="time"
                      aria-label={tf("closes", { day })}
                      aria-invalid={!!problem}
                      className="h-11 rounded-lg border border-input px-2"
                      {...register(`hours.${index}.closes`)}
                    />
                  </div>
                ) : (
                  <span className="text-muted-foreground">{t("Profile.closed")}</span>
                )}
                {problem && (
                  <p className="w-full text-sm font-medium text-destructive">{message(problem)}</p>
                )}
              </div>
            );
          })}
        </Section>

        <Section title={tf("registrations")} hint={tf("registrationsHint")}>
          {REGISTRATION_TYPES.map((type) => (
            <FormField
              key={type}
              id={`registration-${type}`}
              label={tf("number", { name: t(`Registration.${type}`) })}
              error={message(errors.registrations?.[type]?.message)}
              {...register(`registrations.${type}`)}
            />
          ))}
        </Section>

        <div className="grid gap-3 border-t pt-6">
          <p role="alert" className="font-medium text-destructive">
            {failure ?? (Object.keys(errors).length > 0 && tf("fix"))}
          </p>
          <Button type="submit" disabled={isSubmitting} className="sm:justify-self-start">
            {isSubmitting ? tf("saving") : tf("save")}
          </Button>
        </div>
      </fieldset>
    </form>
  );
}
