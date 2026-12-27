import { z } from "zod";
import { parseRand } from "@/lib/format";
import { phoneField } from "@/lib/validation";

export const LEAD_STATUSES = ["contacted", "quoted", "booked", "completed", "lost"] as const;
export const LOST_REASONS = [
  "price",
  "no_reply",
  "too_far",
  "not_available",
  "cancelled",
  "spam",
] as const;
/** What an owner can choose. The booking form and ads fill in the others. */
export const LEAD_SOURCES = ["whatsapp", "call", "referral", "direct"] as const;
export const CHANNELS = ["facebook", "instagram", "qr", "referral", "whatsapp"] as const;
export const KINDS = ["ad", "post"] as const;
export const THEMES = ["problem", "finished_job", "offer", "team", "tip"] as const;

export const STAGES = [
  "identified",
  "contacted",
  "interested",
  "demo",
  "signed_up",
  "live",
  "paying",
  "not_now",
  "declined",
  "do_not_contact",
] as const;
const NO_NEXT_STEP: readonly string[] = ["paying", "not_now", "declined", "do_not_contact"];
export const PROSPECT_SOURCES = [
  "referral",
  "walk_in",
  "supplier",
  "chamber",
  "support_office",
  "trade_body",
  "signage",
  "own_page",
  "came_to_us",
] as const;
export const CONSENTS = ["unknown", "asked", "given", "refused"] as const;

/** All messages are keys in Fields.errors, so they can be translated. */
const name = z.string().trim().min(2, "name").max(120, "name");
const amount = z
  .string()
  .trim()
  .refine((value) => !value || parseRand(value) !== null, "amount");
const day = z.string().min(1, "date");

export const leadSchema = z.object({
  name,
  phone: phoneField,
  source: z.enum(LEAD_SOURCES),
  wants: z.string().trim().max(300, "long"),
  code: z
    .string()
    .trim()
    .refine((value) => !value || /^[a-z0-9]{4,12}$/i.test(value), "code"),
});

export const campaignSchema = z
  .object({
    business_id: z.string().min(1, "choose"),
    name: z.string().trim().min(2, "name").max(80, "name"),
    channel: z.enum(CHANNELS),
    starts_on: day,
    ends_on: day,
    budget: amount,
    kind: z.enum(KINDS),
    theme: z.enum(THEMES),
    message: z.string().trim().max(600, "long"),
    photo_id: z.string(),
  })
  .refine((c) => !c.starts_on || !c.ends_on || c.starts_on <= c.ends_on, {
    path: ["ends_on"],
    message: "order",
  });

export const prospectSchema = z
  .object({
    business_name: name,
    trade: z.string().min(1, "choose"),
    town: z.string().min(1, "choose"),
    contact_name: z.string().trim().max(120, "long"),
    phone: phoneField,
    source: z.enum(PROSPECT_SOURCES),
    found_on: day,
    consent: z.enum(CONSENTS),
    consent_note: z.string().trim().max(300, "long"),
    next_action_on: z.string(),
    notes: z.string().trim().max(1000, "long"),
    is_busy: z.boolean(),
    no_online_booking: z.boolean(),
    stage: z.enum(STAGES),
  })
  .refine((p) => p.next_action_on !== "" || NO_NEXT_STEP.includes(p.stage), {
    path: ["next_action_on"],
    message: "nextStep",
  })
  .refine((p) => p.consent !== "given" || p.consent_note !== "", {
    path: ["consent_note"],
    message: "proof",
  });

export type LeadValues = z.infer<typeof leadSchema>;
export type CampaignValues = z.infer<typeof campaignSchema>;
export type ProspectValues = z.infer<typeof prospectSchema>;
