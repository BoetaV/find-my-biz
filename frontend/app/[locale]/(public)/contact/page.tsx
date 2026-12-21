import { useTranslations } from "next-intl";
import { DraftNotice } from "@/components/legal-page";
import { LegalText } from "@/components/legal-text";
import { buttonVariants } from "@/components/ui/button";
import { COMPANY, fact, LEGAL_REVIEWED } from "@/lib/company";
import { whatsappLink } from "@/lib/format";
import { legalMetadata } from "@/lib/legal-metadata";

export const generateMetadata = () => legalMetadata("contact");

export default function ContactPage() {
  const t = useTranslations("Contact");
  const { email, phone, whatsapp } = COMPANY;
  const details = [
    ["email", email ? `[${email}](mailto:${email})` : fact("email")],
    ["phone", phone ? `[${phone}](tel:${phone.replace(/\s/g, "")})` : fact("phone")],
    ["address", fact("address")],
    ["runBy", `${fact("legalName")}, ${fact("legalStatus")}`],
  ] as const;
  return (
    <div className="grid max-w-3xl gap-8">
      <header className="grid gap-3">
        <h1 className="text-4xl md:text-5xl">{t("title")}</h1>
        <p className="text-lg text-muted-foreground">{t("intro")}</p>
        {!LEGAL_REVIEWED && <DraftNotice />}
      </header>

      <section className="grid justify-items-start gap-4">
        <h2 className="text-2xl">{t("reach")}</h2>
        {whatsapp && (
          <a
            href={whatsappLink(whatsapp, t("message"))}
            className={buttonVariants({ variant: "whatsapp" })}
          >
            {t("whatsapp")}
          </a>
        )}
        <dl className="grid gap-3">
          {details.map(([key, text]) => (
            <div key={key}>
              <dt className="font-semibold">{t(key)}</dt>
              <dd className="min-w-0 break-words">
                <LegalText>{text}</LegalText>
              </dd>
            </div>
          ))}
        </dl>
      </section>

      {(["booking", "page", "privacy"] as const).map((key) => (
        <section key={key} className="grid gap-2">
          <h2 className="text-2xl">{t(`${key}.title`)}</h2>
          <p>{t(`${key}.text`)}</p>
        </section>
      ))}
    </div>
  );
}
