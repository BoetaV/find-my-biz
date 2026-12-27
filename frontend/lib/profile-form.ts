import { z } from "zod";
import type { components } from "@/lib/api/schema";
import { centsToInput, parseRand } from "@/lib/format";
import { phoneField } from "@/lib/validation";
import { WEEKDAYS } from "@/lib/weekdays";

type Business = components["schemas"]["OwnBusinessOut"];
type ProfileBody = components["schemas"]["ProfileIn"];

export const REGISTRATION_TYPES = ["electrical", "plumbing", "gas", "home_builder"] as const;

/** Job lengths to choose from, in minutes. */
export const DURATIONS = [30, 60, 90, 120, 180, 240, 360, 480] as const;

export const MAX_SERVICES = 20;

const amount = z.string().trim();

/** Messages are keys in ProfileForm.errors, so they can be translated. */
export const profileSchema = z
  .object({
    name: z.string().trim().min(2, "name").max(120, "name"),
    description: z.string().trim().max(600, "description"),
    whatsapp_phone: phoneField,
    trade: z.string().min(1, "trade"),
    second_trade: z.string(),
    areas: z.array(z.string()).min(1, "areas").max(30, "areas"),
    other_jobs: z.boolean(),
    services: z
      .array(
        z
          .object({
            serviceId: z.string().optional(),
            // The job in the list of the trade. Left out when the owner typed the name.
            listed: z.string().optional(),
            name: z.string().trim().min(2, "serviceName").max(80, "serviceName"),
            price_type: z.enum(["fixed", "from", "quote"]),
            price: amount,
            per_hour: z.boolean(),
            duration: z.string(),
            featured: z.boolean(),
            callout: amount.refine((value) => !value || parseRand(value) !== null, "callout"),
          })
          .refine((s) => s.price_type === "quote" || (parseRand(s.price) ?? 0) > 0, {
            path: ["price"],
            message: "price",
          }),
      )
      .max(MAX_SERVICES, "tooMany"),
    at_once: z
      .string()
      .trim()
      .refine((value) => /^\d{1,2}$/.test(value) && +value >= 1 && +value <= 50, "atOnce"),
    hours: z.array(
      z
        .object({ open: z.boolean(), opens: z.string(), closes: z.string() })
        .refine((h) => !h.open || (h.opens !== "" && h.opens < h.closes), {
          path: ["closes"],
          message: "hours",
        }),
    ),
    registrations: z.record(
      z.enum(REGISTRATION_TYPES),
      z
        .string()
        .trim()
        .refine((value) => !value || (value.length >= 2 && value.length <= 40), "number"),
    ),
  })
  .refine((values) => !values.trade || values.trade !== values.second_trade, {
    path: ["second_trade"],
    message: "secondTrade",
  });

export type ProfileValues = z.infer<typeof profileSchema>;

export const emptyService = {
  serviceId: undefined,
  listed: undefined,
  name: "",
  price_type: "from",
  price: "",
  per_hour: false,
  duration: "60",
  featured: false,
  callout: "",
} satisfies ProfileValues["services"][number];

export function toFormValues(business: Business | null): ProfileValues {
  const number = (type: (typeof REGISTRATION_TYPES)[number]) =>
    business?.registrations.find((item) => item.type === type)?.registration_number ?? "";
  return {
    name: business?.name ?? "",
    description: business?.description ?? "",
    whatsapp_phone: business?.whatsapp_phone ?? "",
    trade: business?.main_trade.slug ?? "",
    second_trade: business?.second_trade?.slug ?? "",
    other_jobs: business?.other_jobs ?? true,
    areas: business?.areas.map((area) => area.slug) ?? [],
    services:
      business?.services.map((service) => ({
        serviceId: service.id,
        listed: service.trade_service_id ?? undefined,
        name: service.name,
        price_type: service.price_type,
        price: centsToInput(service.price_cents),
        per_hour: service.per_hour,
        duration: String(service.duration_minutes),
        featured: service.featured,
        callout: centsToInput(service.callout_fee_cents),
      })) ?? [],
    at_once: String(business?.bookings_at_once ?? 1),
    hours: WEEKDAYS.map((_, weekday) => {
      const rule = business?.hours.find((item) => item.weekday === weekday);
      return {
        open: !!rule,
        opens: rule?.opens.slice(0, 5) ?? "08:00",
        closes: rule?.closes.slice(0, 5) ?? "17:00",
      };
    }),
    registrations: {
      electrical: number("electrical"),
      plumbing: number("plumbing"),
      gas: number("gas"),
      home_builder: number("home_builder"),
    },
  };
}

export function toRequestBody(values: ProfileValues): ProfileBody {
  return {
    name: values.name,
    description: values.description,
    whatsapp_phone: values.whatsapp_phone,
    trade: values.trade,
    second_trade: values.second_trade || null,
    other_jobs: values.other_jobs,
    areas: values.areas,
    services: values.services.map((service) => ({
      id: service.serviceId ?? null,
      trade_service_id: service.listed ?? null,
      name: service.name,
      price_type: service.price_type,
      price_cents: service.price_type === "quote" ? null : parseRand(service.price),
      per_hour: service.price_type !== "quote" && service.per_hour,
      duration_minutes: Number(service.duration),
      featured: service.featured,
      callout_fee_cents: service.callout ? parseRand(service.callout) : null,
    })),
    bookings_at_once: Number(values.at_once),
    hours: values.hours.flatMap(({ open, opens, closes }, weekday) =>
      open ? [{ weekday, opens, closes }] : [],
    ),
    registrations: REGISTRATION_TYPES.flatMap((type) => {
      const registration_number = values.registrations[type];
      return registration_number ? [{ type, registration_number }] : [];
    }),
  };
}
