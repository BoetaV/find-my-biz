"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { DetailsList } from "@/components/details-list";
import { FormField } from "@/components/form-field";
import { LegalLinks } from "@/components/legal-links";
import { CalloutFee, Price } from "@/components/price";
import { TimePicker } from "@/components/time-picker";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import {
  bookingSchema,
  type BookingValues,
  currentStep,
  isDescribed,
  OTHER,
  type Step,
  STEPS,
} from "@/lib/booking-form";
import { useApiMessage } from "@/lib/api-message";
import { useDates } from "@/lib/dates";
import { formatTime } from "@/lib/format";
import { useRouter } from "@/lib/navigation";
import type messages from "@/messages/en.json";

type ErrorKey = keyof (typeof messages)["Book"]["errors"];
type Props = {
  slug: string;
  name: string;
  services: components["schemas"]["ServiceOut"][];
  /** Whether customers can ask for a job that is not in the list. */
  otherJobs: boolean;
  /** Whether we can send booking messages on WhatsApp. */
  whatsapp: boolean;
};

export function BookingForm({ slug, name, services: listed, otherJobs, whatsapp }: Props) {
  const t = useTranslations("Book");
  const tf = useTranslations("Form");
  const router = useRouter();
  const dates = useDates();
  const say = useApiMessage();
  const query = useSearchParams();
  const services = [
    ...listed,
    ...(otherJobs
      ? [
          {
            id: OTHER,
            name: t("other"),
            price_type: "quote" as const,
            price_cents: null,
            per_hour: false,
            callout_fee_cents: null,
          },
        ]
      : []),
  ];
  // A link from a profile, a search or an ad can bring the service along.
  const [linked] = useState(() => services.find(({ id }) => id === query.get("service"))?.id);
  const wanted = query.get("step") ?? (linked ? "time" : null);
  const [serviceId, setServiceId] = useState(linked);
  const [start, setStart] = useState<string>();
  const [details, setDetails] = useState<BookingValues>();
  const [sending, setSending] = useState(false);
  const [failure, setFailure] = useState<string>();
  const heading = useRef<HTMLHeadingElement>(null);
  const { register, handleSubmit, setError, formState } = useForm<BookingValues>({
    resolver: zodResolver(bookingSchema),
    defaultValues: { name: "", phone: "", suburb: "", details: "", email: "", whatsapp: false },
  });
  const { errors } = formState;
  const message = (key?: string) => key && t(`errors.${key as ErrorKey}`);

  const service = services.find(({ id }) => id === serviceId);
  const step = currentStep(wanted ?? "service", {
    service: !!service,
    time: !!start,
    details: !!details && isDescribed(serviceId, details.details),
  });

  // Each step has its own address, so the phone's back button goes one step back.
  function go(to: Step) {
    setFailure(undefined);
    window.history.pushState(null, "", `?step=${to}`);
  }

  const shown = useRef(step);
  useEffect(() => {
    if (shown.current === step) return;
    shown.current = step;
    heading.current?.focus();
    window.scrollTo({ top: 0 });
  }, [step]);

  async function send() {
    if (!service || !start || !details) return;
    setSending(true);
    setFailure(undefined);
    try {
      const { data, error } = await api.POST("/api/v1/businesses/{slug}/bookings", {
        params: { path: { slug } },
        body: {
          name: details.name,
          phone: details.phone,
          suburb: details.suburb,
          details: details.details,
          email: details.email || null,
          // The words they agreed to are kept with the booking.
          whatsapp_consent: details.whatsapp ? t("whatsappConsent", { name }) : null,
          service_id: service.id === OTHER ? null : service.id,
          starts_at: start,
        },
      });
      if (data) {
        router.replace(`/booking/${data.manage_token}`);
        return; // Stay busy until the next page is there, so nobody sends twice.
      }
      const detail: unknown = (error as { detail?: unknown } | undefined)?.detail;
      setFailure(typeof detail === "string" ? say(detail) : tf("errors.invalid"));
    } catch {
      setFailure(tf("errors.network"));
    }
    setSending(false);
  }

  return (
    <div className="grid gap-6">
      <div className="grid gap-1">
        <p className="text-muted-foreground">
          {t("progress", { number: STEPS.indexOf(step) + 1, total: STEPS.length })}
        </p>
        <h2 ref={heading} tabIndex={-1} className="text-2xl outline-none">
          {t(`steps.${step}`)}
        </h2>
      </div>

      {step === "service" && (
        <ul className="grid gap-3">
          {services.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                aria-pressed={item.id === serviceId}
                className="flex min-h-14 w-full flex-wrap items-center justify-between gap-x-6 gap-y-1 rounded-xl border border-input p-4 text-left hover:bg-muted aria-pressed:border-primary aria-pressed:bg-secondary"
                onClick={() => {
                  if (item.id !== serviceId) setStart(undefined);
                  setServiceId(item.id);
                  go("time");
                }}
              >
                <span className="min-w-0 font-semibold break-words">{item.name}</span>
                <span>
                  <Price {...item} />
                </span>
                {item.id === OTHER && (
                  <span className="w-full text-sm text-muted-foreground">{t("otherHint")}</span>
                )}
                {!!item.callout_fee_cents && (
                  <span className="w-full text-sm text-muted-foreground">
                    <CalloutFee {...item} />
                  </span>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}

      {step === "time" && service && (
        <TimePicker
          slug={slug}
          serviceId={service.id === OTHER ? undefined : service.id}
          chosen={start}
          onChoose={(moment) => {
            setStart(moment);
            go(details && isDescribed(serviceId, details.details) ? "confirm" : "details");
          }}
        />
      )}

      {/* Stays in the page while hidden, so going back never loses what was typed. */}
      <form
        method="post"
        noValidate
        hidden={step !== "details"}
        className="grid gap-5 [&[hidden]]:hidden"
        onSubmit={handleSubmit((values) => {
          if (!isDescribed(serviceId, values.details)) {
            setError("details", { message: "describe" }, { shouldFocus: true });
            return;
          }
          setDetails(values);
          go("confirm");
        })}
      >
        <p>{t("purpose", { name })}</p>
        <FormField
          id="name"
          label={tf("name")}
          autoComplete="name"
          error={message(errors.name?.message)}
          {...register("name")}
        />
        <FormField
          id="phone"
          label={tf("phone")}
          hint={tf("phoneHint")}
          type="tel"
          inputMode="tel"
          autoComplete="tel"
          error={message(errors.phone?.message)}
          {...register("phone")}
        />
        <FormField
          id="suburb"
          label={t("suburb")}
          hint={t("suburbHint")}
          error={message(errors.suburb?.message)}
          {...register("suburb")}
        />
        <div className="grid gap-2">
          <Label htmlFor="details" className="text-base">
            {serviceId === OTHER ? t("otherProblem") : t("problem")}
          </Label>
          <p id="details-hint" className="text-sm text-muted-foreground">
            {serviceId === OTHER ? t("otherProblemHint") : t("problemHint")}
          </p>
          <textarea
            id="details"
            rows={3}
            maxLength={1000}
            aria-describedby={errors.details ? "details-hint details-error" : "details-hint"}
            aria-invalid={!!errors.details}
            className="w-full rounded-lg border border-input p-3 text-base"
            {...register("details")}
          />
          {errors.details && (
            <p id="details-error" className="text-sm font-medium text-destructive">
              {message(errors.details.message)}
            </p>
          )}
        </div>
        <FormField
          id="email"
          label={t("email")}
          hint={t("emailHint")}
          type="email"
          inputMode="email"
          autoComplete="email"
          error={message(errors.email?.message)}
          {...register("email")}
        />
        {whatsapp && (
          <label className="flex min-h-11 items-start gap-3">
            <input
              type="checkbox"
              className="mt-0.5 size-6 shrink-0 accent-primary"
              {...register("whatsapp")}
            />
            <span className="min-w-0 break-words">{t("whatsappConsent", { name })}</span>
          </label>
        )}
        <LegalLinks sentence="booking" />
        <Button type="submit" variant="highlight" className="sm:justify-self-start">
          {t("check")}
        </Button>
      </form>

      {step === "confirm" && service && start && details && (
        <div className="grid gap-5">
          <DetailsList>
            <dt>{t("summary.service")}</dt>
            <dd className="font-semibold">
              {service.name}, <Price {...service} />
            </dd>
            <dt>{t("summary.time")}</dt>
            <dd className="font-semibold">
              {dates.day(start)}, {formatTime(start)}
            </dd>
            <dt>{t("summary.contact")}</dt>
            <dd>
              {details.name}, {details.phone}
              {details.email && `, ${details.email}`}
            </dd>
            {details.whatsapp && (
              <>
                <dt>{t("summary.whatsapp")}</dt>
                <dd>{t("whatsappOn")}</dd>
              </>
            )}
            <dt>{t("summary.area")}</dt>
            <dd>{details.suburb}</dd>
            {details.details && (
              <>
                <dt>{t("summary.problem")}</dt>
                <dd className="whitespace-pre-line">{details.details}</dd>
              </>
            )}
          </DetailsList>
          <p>{t("notConfirmed", { name })}</p>
          <p role="alert" className="font-medium text-destructive empty:hidden">
            {failure}
          </p>
          <div className="flex flex-wrap gap-2">
            <Button
              variant="highlight"
              className="w-full sm:w-auto"
              disabled={sending}
              onClick={send}
            >
              {sending ? t("sending") : t("send")}
            </Button>
            <Button variant="outline" disabled={sending} onClick={() => go("time")}>
              {t("changeTime")}
            </Button>
            <Button variant="outline" disabled={sending} onClick={() => go("details")}>
              {t("changeDetails")}
            </Button>
          </div>
        </div>
      )}

      {(step === "time" || step === "details") && (
        <Button
          variant="outline"
          className="justify-self-start"
          onClick={() => go(step === "time" ? "service" : "time")}
        >
          {t("back")}
        </Button>
      )}
    </div>
  );
}
