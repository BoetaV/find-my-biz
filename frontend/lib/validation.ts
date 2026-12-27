import { z } from "zod";

/** A quick check for typing mistakes. The API does the full check and stores E.164. */
export const phoneField = z
  .string()
  .trim()
  .refine((value) => /^(\+?27|0)[1-9]\d{8}$/.test(value.replace(/[\s()-]/g, "")), "phone");

/** Messages are keys in Form.errors, so they can be translated. */
export const loginSchema = z.object({
  email: z.string().trim().pipe(z.email("email")),
  password: z.string().min(1, "passwordRequired").max(128),
});

export const forgotPasswordSchema = loginSchema.pick({ email: true });

export const resetPasswordSchema = z.object({
  password: z.string().min(10, "password").max(128, "password"),
});

export const registerSchema = z.object({
  name: z.string().trim().min(2, "name").max(120, "name"),
  email: z.string().trim().pipe(z.email("email")),
  phone: phoneField,
  password: z.string().min(10, "password").max(128, "password"),
});
