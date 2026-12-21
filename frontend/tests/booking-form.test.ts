import { expect, it } from "vitest";
import { bookingSchema, currentStep } from "@/lib/booking-form";

const filled = {
  name: "Sipho",
  phone: "082 123 4567",
  suburb: "Walmer",
  details: "",
  email: "",
  whatsapp: false,
};

it("needs only a name, a phone number and an area", () => {
  expect(bookingSchema.safeParse(filled).success).toBe(true);
});

it.each([
  [{ name: " " }, "name"],
  [{ phone: "123" }, "phone"],
  [{ suburb: "" }, "suburb"],
  [{ email: "sipho@" }, "email"],
])("explains what is wrong: %j", (change, message) => {
  const result = bookingSchema.safeParse({ ...filled, ...change });
  expect(result.error?.issues.map((issue) => issue.message)).toEqual([message]);
});

it("never shows a step before the ones it needs are done", () => {
  expect(currentStep("confirm", {})).toBe("service");
  expect(currentStep("confirm", { service: true })).toBe("time");
  expect(currentStep("details", { service: true, time: true })).toBe("details");
  expect(currentStep("time", { service: true, time: true, details: true })).toBe("time");
  expect(currentStep("nonsense", { service: true, time: true, details: true })).toBe("confirm");
});
