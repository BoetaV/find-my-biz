import { describe, expect, it } from "vitest";
import { loginSchema, registerSchema } from "@/lib/validation";

const valid = {
  name: "Thandi",
  email: "thandi@example.com",
  phone: "082 123 4567",
  password: "a-long-password",
};

describe("registerSchema", () => {
  it.each(["082 123 4567", "+27 82 123 4567", "27821234567", "(041) 123-4567"])(
    "accepts %s",
    (phone) => expect(registerSchema.safeParse({ ...valid, phone }).success).toBe(true),
  );

  it.each([
    ["phone", "082 123 456"],
    ["email", "thandi@"],
    ["password", "short"],
    ["name", " "],
  ])("rejects a bad %s with its own message key", (field, value) => {
    const result = registerSchema.safeParse({ ...valid, [field]: value });
    expect(result.error?.issues.map((i) => [i.path[0], i.message])).toEqual([[field, field]]);
  });
});

it("login does not reveal the password rules", () => {
  expect(loginSchema.safeParse({ email: valid.email, password: "x" }).success).toBe(true);
});
