import { useTranslations } from "next-intl";
import { LegalPage } from "@/components/legal-page";
import { privacy } from "@/content/privacy";
import { legalMetadata } from "@/lib/legal-metadata";

export const generateMetadata = () => legalMetadata("privacy");

export default function PrivacyPage() {
  const t = useTranslations("Legal");
  return <LegalPage title={t("privacy")} sections={privacy} />;
}
