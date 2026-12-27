import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import { LoginForm } from "@/components/auth-form";
import { Link } from "@/lib/navigation";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Login"))("heading") };
}

export default function LoginPage() {
  const t = useTranslations("Login");
  return (
    <div className="mx-auto grid max-w-md gap-6">
      <h1 className="text-3xl">{t("heading")}</h1>
      <LoginForm />
      <Link
        href="/forgot-password"
        className="inline-flex min-h-11 items-center justify-self-start text-primary underline"
      >
        {t("forgot")}
      </Link>
      <p>
        {t("switch")}{" "}
        <Link href="/register" className="inline-flex min-h-11 items-center text-primary underline">
          {t("switchLink")}
        </Link>
      </p>
    </div>
  );
}
