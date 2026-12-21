import { useLocale, useTranslations } from "next-intl";
import { LegalText } from "@/components/legal-text";
import type { Section } from "@/content/types";
import { LEGAL_DATE, LEGAL_REVIEWED } from "@/lib/company";
import { useDates } from "@/lib/dates";
import { languageOf } from "@/lib/languages";

type Props = { title: string; sections: Section[] };

/** The texts are in English only until the legal adviser has approved them. */
export function LegalPage({ title, sections }: Props) {
  const t = useTranslations("Legal");
  const dates = useDates();
  const english = languageOf(useLocale()) === "en";
  return (
    <article className="grid max-w-3xl gap-8">
      <header className="grid gap-3">
        <h1 className="text-4xl md:text-5xl">{title}</h1>
        <p className="text-muted-foreground">{t("date", { date: dates.date(LEGAL_DATE) })}</p>
        {!english && <p>{t("englishOnly")}</p>}
        {!LEGAL_REVIEWED && <DraftNotice />}
      </header>
      <div lang="en-ZA" className="grid gap-8 leading-relaxed">
        {sections.map(({ id, heading, body }) => (
          <section key={id} id={id} className="grid gap-3">
            <h2 className="text-2xl">{heading}</h2>
            {body.map((block, index) =>
              typeof block === "string" ? (
                <p key={index} className="min-w-0 break-words">
                  <LegalText>{block}</LegalText>
                </p>
              ) : (
                <ul key={index} className="grid list-disc gap-2 pl-5">
                  {block.map((item) => (
                    <li key={item} className="min-w-0 break-words">
                      <LegalText>{item}</LegalText>
                    </li>
                  ))}
                </ul>
              ),
            )}
          </section>
        ))}
      </div>
    </article>
  );
}

export function DraftNotice() {
  const t = useTranslations("Legal");
  return (
    <p className="rounded-xl border-l-4 border-highlight bg-muted p-4 font-semibold">
      {t("draft")}
    </p>
  );
}
