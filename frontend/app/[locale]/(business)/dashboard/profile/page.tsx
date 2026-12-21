import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { Suspense } from "react";
import { ProfileForm } from "@/components/profile-form";
import { getOwnBusiness, getSearchOptions, requireRole } from "@/lib/api/server";

const PILOT_AREA = "Nelson Mandela Bay";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("ProfileForm"))("title") };
}

async function Editor() {
  await requireRole("owner");
  const [business, { categories, places }] = await Promise.all([
    getOwnBusiness(),
    getSearchOptions(),
  ]);
  const towns = Object.groupBy(
    places.filter((place) => place.kind === "town"),
    (place) => place.parent_name ?? "",
  );
  // The pilot area comes first.
  const districts = Object.entries(towns).sort(
    ([a], [b]) => Number(b === PILOT_AREA) - Number(a === PILOT_AREA) || a.localeCompare(b),
  );
  return (
    <ProfileForm
      business={business}
      tradeGroups={categories.map(({ name, trades }) => ({ name, options: trades }))}
      areaGroups={districts.map(([name, items = []]) => ({
        name,
        options: items.map(({ slug, name, aliases }) => ({
          slug,
          name: aliases[0] ? `${name} (${aliases[0]})` : name,
        })),
      }))}
    />
  );
}

export default function ProfilePage() {
  const t = useTranslations("ProfileForm");
  return (
    <div className="mx-auto grid w-full max-w-3xl gap-6">
      <Link
        href="/dashboard"
        className="inline-flex min-h-11 items-center justify-self-start text-primary underline"
      >
        {t("back")}
      </Link>
      <h1 className="text-3xl">{t("title")}</h1>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Editor />
      </Suspense>
    </div>
  );
}
