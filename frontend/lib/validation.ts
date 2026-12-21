import { z } from "zod";

/** Messages are keys in Form.errors, so they can be translated. */
export const loginSchema = z.object({
  email: z.string().trim().pipe(z.email("email")),
  password: z.string().min(1, "passwordRequired").max(128),
});

export const registerSchema = z.object({
  name: z.string().trim().min(2, "name").max(120, "name"),
  email: z.string().trim().pipe(z.email("email")),
  // A quick check for typing mistakes. The API does the full check and stores E.164.
  phone: z
    .string()
    .trim()
    .refine((value) => /^(\+?27|0)[1-9]\d{8}$/.test(value.replace(/[\s()-]/g, "")), "phone"),
  password: z.string().min(10, "password").max(128, "password"),
});
