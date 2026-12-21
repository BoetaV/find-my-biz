import { useTranslations } from "next-intl";
import { LegalPage } from "@/components/legal-page";
import { terms } from "@/content/terms";
import { legalMetadata } from "@/lib/legal-metadata";

export const generateMetadata = () => legalMetadata("terms");

export default function TermsPage() {
  const t = useTranslations("Legal");
  return <LegalPage title={t("terms")} sections={terms} />;
}
