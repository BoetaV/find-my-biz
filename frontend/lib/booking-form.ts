import { z } from "zod";
import { phoneField } from "@/lib/validation";

/** Messages are keys in Book.errors, so they can be translated. */
export const bookingSchema = z.object({
  name: z.string().trim().min(2, "name").max(120, "name"),
  phone: phoneField,
  suburb: z.string().trim().min(2, "suburb").max(120, "suburb"),
  details: z.string().trim().max(1000, "details"),
  email: z.union([z.literal(""), z.string().trim().pipe(z.email("email"))], "email"),
  // Never ticked beforehand: a box that is already ticked is not consent.
  whatsapp: z.boolean(),
});

/** The service id for a job that is not in the list. */
export const OTHER = "other";

/** A job that is not in the list needs a description, or nobody can answer. */
export const isDescribed = (serviceId: string | undefined, details: string) =>
  serviceId !== OTHER || details.trim().length >= 10;

export type BookingValues = z.infer<typeof bookingSchema>;

export const STEPS = ["service", "time", "details", "confirm"] as const;
export type Step = (typeof STEPS)[number];

/** The step in the address, or the first one the visitor still has to finish before it. */
export function currentStep(wanted: string | null, done: Partial<Record<Step, boolean>>): Step {
  for (const step of STEPS) if (step === wanted || !done[step]) return step;
  return "confirm";
}
