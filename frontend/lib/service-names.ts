import type { Language } from "@/lib/languages";
import services from "@/messages/services.json";

const names: Record<string, Partial<Record<Language, string>>> = services;

/**
 * The name of a service from the list of a trade. What a business typed itself stays as it is.
 * The list is long, so use this in Server Components and pass the result on.
 */
export const serviceName = (language: Language, name: string) => names[name]?.[language] ?? name;
