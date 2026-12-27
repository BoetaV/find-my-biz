"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { type ReactNode, useState } from "react";
import { useFieldArray, useForm, useWatch } from "react-hook-form";
import { FormField } from "@/components/form-field";
import { SelectField } from "@/components/select-field";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import {
  DURATIONS,
  emptyService,
  MAX_SERVICES,
  profileSchema,
  type ProfileValues,
  REGISTRATION_TYPES,
  toFormValues,
  toRequestBody,
} from "@/lib/profile-form";
import { useReady } from "@/lib/use-ready";
import { cn } from "@/lib/utils";
import { WEEKDAYS } from "@/lib/weekdays";
import type messages from "@/messages/en.json";

type ErrorKey = keyof (typeof messages)["ProfileForm"]["errors"];
type Area = { slug: string; name: string };
type Group = Area & { options: Area[] };

type Props = {
  business: components["schemas"]["OwnBusinessOut"] | null;
  categories: components["schemas"]["TradeCategoryOut"][];
  areaGroups: Group[];
  provinces: Area[];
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

export function ProfileForm({ business, categories, areaGroups, provinces }: Props) {
  const t = useTranslations();
  const tf = useTranslations("ProfileForm");
  const router = useRouter();
  const ready = useReady();
  const [failure, setFailure] = useState<string>();
  const [saved] = useState(() => toFormValues(business));
  const { control, register, handleSubmit, getValues, setValue, formState } =
    useForm<ProfileValues>({
      resolver: zodResolver(profileSchema),
      defaultValues: saved,
    });
  const services = useFieldArray({ control, name: "services", keyName: "key" });
  const watched = useWatch({
    control,
    name: ["services", "hours", "trade", "second_trade", "areas"],
  });
  const trades = categories.flatMap((category) => category.trades);
  // A second trade has a list of jobs only after we approved it.
  const second = business?.second_trade_status === "approved" ? business.second_trade?.slug : null;
  const listsFor = (main: string, other: string) =>
    trades.filter(({ slug }) => slug === main || (slug === second && slug === other));
  const lists = listsFor(watched[2], watched[3]);
  const secondStatus =
    watched[3] && watched[3] === business?.second_trade?.slug && business.second_trade_status;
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

  /** Jobs of a trade that is no longer chosen go away. What the owner typed stays. */
  function tidyServices() {
    const [main, other] = getValues(["trade", "second_trade"]);
    const known = new Set(listsFor(main, other).flatMap((t) => t.services.map(({ id }) => id)));
    const kept = getValues("services").filter(({ listed }) => !listed || known.has(listed));
    if (kept.length < getValues("services").length) services.replace(kept);
  }

  function toggle(job: { id: string; name: string }) {
    const index = getValues("services").findIndex(({ listed }) => listed === job.id);
    if (index >= 0) services.remove(index);
    else
      services.append({ ...emptyService, listed: job.id, name: job.name }, { shouldFocus: false });
  }

  const tradeOptions = (without?: string) =>
    categories.map((category) => (
      <optgroup key={category.slug} label={category.name}>
        {category.trades
          .filter(({ slug }) => slug !== without)
          .map(({ slug, name }) => (
            <option key={slug} value={slug}>
              {name}
            </option>
          ))}
      </optgroup>
    ));

  const areaBox = (area: Area, text: string, strong = false) => (
    <label
      key={area.slug}
      className={cn("flex min-h-11 items-center gap-3", strong && "font-semibold")}
    >
      <input
        type="checkbox"
        value={area.slug}
        className="size-5 shrink-0 accent-primary"
        {...register("areas")}
      />
      {text}
    </label>
  );

  const areaBoxes = areaGroups.map((group) => (
    // Closed groups keep the form short on a phone. Groups with a saved choice start open.
    <details
      key={group.slug}
      open={[group, ...group.options].some(({ slug }) => saved.areas.includes(slug))}
      className="rounded-lg border px-4"
    >
      <summary className="flex min-h-11 cursor-pointer items-center justify-between gap-3 font-semibold">
        {group.name}
        <span className="font-normal text-muted-foreground">
          {tf("chosen", {
            count: [group, ...group.options].filter(({ slug }) => watched[4].includes(slug)).length,
          })}
        </span>
      </summary>
      <div className="grid gap-x-4 pb-2 sm:grid-cols-2 md:grid-cols-3">
        <div className="sm:col-span-2 md:col-span-3">
          {areaBox(group, tf("wholeArea", { area: group.name }), true)}
        </div>
        {group.options.map((option) => areaBox(option, option.name))}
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

        <Section title={tf("trades")} hint={business?.name_locked ? undefined : tf("tradesHint")}>
          {business?.name_locked ? (
            <p>{tf("tradeLocked", { trade: business.main_trade.name })}</p>
          ) : (
            <SelectField
              id="trade"
              label={tf("mainTrade")}
              error={message(errors.trade?.message)}
              {...register("trade", { onChange: tidyServices })}
            >
              <option value="" disabled>
                {tf("chooseTrade")}
              </option>
              {tradeOptions()}
            </SelectField>
          )}
          <SelectField
            id="second-trade"
            label={tf("secondTrade")}
            hint={tf("secondTradeHint")}
            error={message(errors.second_trade?.message)}
            {...register("second_trade", { onChange: tidyServices })}
          >
            <option value="">{tf("noSecondTrade")}</option>
            {tradeOptions(watched[2])}
          </SelectField>
          {secondStatus && <p className="font-medium">{tf(`secondTradeStatus.${secondStatus}`)}</p>}
        </Section>

        <Section title={tf("areas")} hint={tf("areasHint")} error={message(errors.areas?.message)}>
          {provinces.map((province) =>
            areaBox(province, tf("wholeProvince", { area: province.name }), true),
          )}
          {areaBoxes}
        </Section>

        <Section
          title={tf("services")}
          hint={lists.length ? tf("servicesHint") : tf("servicesFirst")}
          error={message(errors.services?.root?.message ?? errors.services?.message)}
        >
          {lists.map((trade) => (
            <div key={trade.slug} role="group" aria-label={tf("listOf", { trade: trade.name })}>
              {lists.length > 1 && <h3 className="text-lg font-bold">{trade.name}</h3>}
              <div className="grid gap-x-4 sm:grid-cols-2">
                {trade.services.map((job) => (
                  <label key={job.id} className="flex min-h-11 items-center gap-3">
                    <input
                      type="checkbox"
                      className="size-5 shrink-0 accent-primary"
                      // From the list itself, so the tick shows at once. Watched values come a moment later.
                      checked={services.fields.some(({ listed }) => listed === job.id)}
                      onChange={() => toggle(job)}
                    />
                    {job.name}
                  </label>
                ))}
              </div>
            </div>
          ))}
          {services.fields.map((field, index) => {
            const problems = errors.services?.[index];
            return (
              <div
                key={field.key}
                role="group"
                aria-label={field.listed ? field.name : tf("service", { number: index + 1 })}
                className="grid gap-4 rounded-xl border p-4 sm:grid-cols-2"
              >
                <div className="sm:col-span-2">
                  {field.listed ? (
                    <h3 className="text-lg font-bold">{field.name}</h3>
                  ) : (
                    <FormField
                      id={`service-${index}-name`}
                      label={tf("serviceName")}
                      error={message(problems?.name?.message)}
                      {...register(`services.${index}.name`)}
                    />
                  )}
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
                {watched[0][index]?.price_type !== "quote" && (
                  <label className="flex min-h-11 items-center gap-3 sm:col-span-2">
                    <input
                      type="checkbox"
                      className="size-5 shrink-0 accent-primary"
                      {...register(`services.${index}.per_hour`)}
                    />
                    {tf("perHour")}
                  </label>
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
                <label className="flex min-h-11 items-start gap-3 sm:col-span-2">
                  <input
                    type="checkbox"
                    className="mt-0.5 size-5 shrink-0 accent-primary"
                    {...register(`services.${index}.featured`, {
                      // Only one service stands at the top.
                      onChange: (event: { target: { checked: boolean } }) => {
                        if (!event.target.checked) return;
                        getValues("services").forEach((_, other) => {
                          if (other !== index) setValue(`services.${other}.featured`, false);
                        });
                      },
                    })}
                  />
                  <span>
                    {tf("featured")}
                    <span className="block text-sm text-muted-foreground">
                      {tf("featuredHint")}
                    </span>
                  </span>
                </label>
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
          {services.fields.length < MAX_SERVICES && (
            <Button
              variant="outline"
              className="justify-self-start"
              onClick={() => services.append(emptyService)}
            >
              {tf("addService")}
            </Button>
          )}
          <label className="flex min-h-11 items-start gap-3">
            <input
              type="checkbox"
              className="mt-0.5 size-5 shrink-0 accent-primary"
              {...register("other_jobs")}
            />
            <span>
              {tf("otherJobs")}
              <span className="block text-sm text-muted-foreground">{tf("otherJobsHint")}</span>
            </span>
          </label>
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
