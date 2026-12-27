import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { ResetPasswordForm } from "@/components/password-forms";

export async function generateMetadata(): Promise<Metadata> {
  return {
    title: (await getTranslations("ResetPassword"))("heading"),
    robots: { index: false, follow: false },
    referrer: "no-referrer",
  };
}

export default function ResetPasswordPage() {
  return (
    <div className="mx-auto grid max-w-md gap-6">
      <ResetPasswordForm />
    </div>
  );
}
