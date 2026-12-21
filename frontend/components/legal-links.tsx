import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Link } from "@/lib/navigation";

/** Opens in a new tab, so that a form that is half filled in stays as it is. */
export function LegalLinks({ sentence }: { sentence: "signUp" | "booking" }) {
  const t = useTranslations("Legal");
  const link = (href: string, words: ReactNode) => (
    <Link href={href} target="_blank" className="text-primary underline">
      {words}
    </Link>
  );
  return (
    <p className="text-sm text-muted-foreground">
      {t.rich(sentence, {
        terms: (words) => link("/terms", words),
        privacy: (words) => link("/privacy", words),
      })}
    </p>
  );
}
