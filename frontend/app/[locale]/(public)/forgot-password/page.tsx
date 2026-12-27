import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { ForgotPasswordForm } from "@/components/password-forms";

export async function generateMetadata(): Promise<Metadata> {
  return {
    title: (await getTranslations("ForgotPassword"))("heading"),
    robots: { index: false, follow: false },
  };
}

export default function ForgotPasswordPage() {
  return (
    <div className="mx-auto grid max-w-md gap-6">
      <ForgotPasswordForm />
    </div>
  );
}
