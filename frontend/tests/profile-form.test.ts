import { expect, it } from "vitest";
import { profileSchema, toFormValues, toRequestBody } from "@/lib/profile-form";

const filled = {
  ...toFormValues(null),
  name: "Test Plumbing",
  whatsapp_phone: "082 123 4567",
  trade: "plumbers",
  areas: ["gqeberha"],
  services: [
    { name: "Fix a leak", price_type: "from" as const, price: "R1 250,50", per_hour: true, featured: true, duration: "90", callout: "" },
    { listed: "job-1", name: "Replace geyser", price_type: "quote" as const, price: "99", per_hour: true, featured: false, duration: "60", callout: "300" },
  ],
};

it("sends whole cents, and no price for a quote", () => {
  const body = toRequestBody(profileSchema.parse(filled));
  expect(body.services).toEqual([
    { id: null, trade_service_id: null, name: "Fix a leak", price_type: "from", price_cents: 125050, per_hour: true, featured: true, duration_minutes: 90, callout_fee_cents: null },
    { id: null, trade_service_id: "job-1", name: "Replace geyser", price_type: "quote", price_cents: null, per_hour: false, featured: false, duration_minutes: 60, callout_fee_cents: 30000 },
  ]);
});

it("sends how many bookings can run at once, starting from one", () => {
  expect(toRequestBody(profileSchema.parse(filled)).bookings_at_once).toBe(1);
  const shop = profileSchema.parse({ ...filled, at_once: " 3 " });
  expect(toRequestBody(shop).bookings_at_once).toBe(3);
});

it("sends only open days and registration numbers that were filled in", () => {
  const hours = filled.hours.map((day, i) => ({ ...day, open: i === 5 }));
  const registrations = { ...filled.registrations, gas: " 123 " };
  const body = toRequestBody(profileSchema.parse({ ...filled, hours, registrations }));
  expect(body.hours).toEqual([{ weekday: 5, opens: "08:00", closes: "17:00" }]);
  expect(body.registrations).toEqual([{ type: "gas", registration_number: "123" }]);
});

it.each([
  [{ at_once: "0" }, "atOnce"],
  [{ at_once: "two" }, "atOnce"],
  [{ trade: "" }, "trade"],
  [{ second_trade: "plumbers" }, "secondTrade"],
  [{ areas: [] }, "areas"],
  [{ services: [{ ...filled.services[0], price: "abc" }] }, "price"],
  [{ services: [{ ...filled.services[0], price: "0" }] }, "price"],
  [{ hours: [{ open: true, opens: "17:00", closes: "08:00" }] }, "hours"],
])("explains what is wrong: %j", (change, message) => {
  const result = profileSchema.safeParse({ ...filled, ...change });
  expect(result.error?.issues.map((issue) => issue.message)).toEqual([message]);
});
