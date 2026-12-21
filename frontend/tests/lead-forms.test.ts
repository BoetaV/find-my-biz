import { expect, it } from "vitest";
import { campaignSchema, leadSchema, prospectSchema } from "@/lib/lead-forms";

const issues = (result: { error?: { issues: { message: string }[] } }) =>
  result.error?.issues.map((issue) => issue.message) ?? [];

const lead = { name: "Nomsa", phone: "0821234567", source: "whatsapp", wants: "", code: "" };
const campaign = {
  business_id: "x",
  name: "Leaking taps",
  channel: "facebook",
  starts_on: "2026-12-21",
  ends_on: "2026-12-28",
  budget: "500",
  kind: "ad",
  theme: "problem",
  message: "",
  photo_id: "",
};
const prospect = {
  business_name: "Bongani Roofing",
  trade: "roofers",
  town: "despatch",
  contact_name: "",
  phone: "0731234567",
  source: "referral",
  found_on: "2026-12-21",
  consent: "unknown",
  consent_note: "",
  next_action_on: "2026-12-22",
  notes: "",
  is_busy: false,
  no_online_booking: true,
  stage: "identified",
};

it.each([
  [leadSchema, lead, {}, []],
  [leadSchema, lead, { code: "abc123" }, []],
  [leadSchema, lead, { code: "Ref: 1" }, ["code"]],
  [campaignSchema, campaign, {}, []],
  [campaignSchema, campaign, { budget: "" }, []],
  [campaignSchema, campaign, { budget: "R5k" }, ["amount"]],
  [campaignSchema, campaign, { ends_on: "2026-12-20" }, ["order"]],
  [prospectSchema, prospect, {}, []],
  [prospectSchema, prospect, { next_action_on: "" }, ["nextStep"]],
  [prospectSchema, prospect, { next_action_on: "", stage: "do_not_contact" }, []],
  [prospectSchema, prospect, { consent: "given" }, ["proof"]],
])("checks a form: %#", (schema, valid, change, expected) => {
  expect(issues(schema.safeParse({ ...valid, ...change }))).toEqual(expected);
});

it("sends only its own fields", () => {
  expect(prospectSchema.parse({ ...prospect, score: 100, id: "x" })).not.toHaveProperty("score");
});
