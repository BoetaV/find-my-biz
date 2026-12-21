import { useTranslations } from "next-intl";
import type { FieldError } from "react-hook-form";
import type messages from "@/messages/en.json";

type ErrorKey = keyof (typeof messages)["Fields"]["errors"];

/** The text for a validation message that is a key in Fields.errors. */
export function useFieldError() {
  const t = useTranslations("Fields.errors");
  return (error?: FieldError) => (error?.message ? t(error.message as ErrorKey) : undefined);
}
