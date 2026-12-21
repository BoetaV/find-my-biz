import type { Language } from "@/lib/languages";
import trades from "@/messages/trades.json";

const names: Record<string, Partial<Record<Language, string>>> = trades;

/** The name of a trade or a group of trades. One that has no translation yet stays in English. */
export const tradeName = (language: Language, item: { slug: string; name: string }) =>
  names[item.slug]?.[language] ?? item.name;
