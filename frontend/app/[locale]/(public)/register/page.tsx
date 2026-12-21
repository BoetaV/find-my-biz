import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import { RegisterForm } from "@/components/auth-form";
import { Link } from "@/lib/navigation";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Register"))("heading") };
}

export default function RegisterPage() {
  const t = useTranslations("Register");
  return (
    <div className="mx-auto grid max-w-md gap-6">
      <h1 className="text-3xl">{t("heading")}</h1>
      <RegisterForm />
      <p>
        {t("switch")}{" "}
        <Link href="/login" className="inline-flex min-h-11 items-center text-primary underline">
          {t("switchLink")}
        </Link>
      </p>
    </div>
  );
}
