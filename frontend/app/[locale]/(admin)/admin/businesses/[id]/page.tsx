import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import {
  BusinessDecision,
  RegistrationCheck,
  SecondTradeDecision,
} from "@/components/admin-actions";
import { BusinessSummary } from "@/components/business-summary";
import { HoursTable } from "@/components/hours-table";
import { Photo } from "@/components/photo";
import { ServiceList } from "@/components/service-list";
import { requireRole, sessionApi } from "@/lib/api/server";
import { formatDate } from "@/lib/format";

type Props = PageProps<"/[locale]/admin/businesses/[id]">;

async function Review({ params }: Pick<Props, "params">) {
  await requireRole("admin");
  const { id } = await params;
  const { data: business, response } = await (
    await sessionApi()
  ).GET("/api/v1/admin/businesses/{business_id}", { params: { path: { business_id: id } } });
  if (response.status === 404 || response.status === 422) notFound();
  if (!business) throw new Error("Business request failed");
  const t = await getTranslations("Admin");
  const names = await getTranslations("Registration");
  return (
    <>
      <h1 className="text-3xl break-words">{business.name}</h1>
      <BusinessSummary business={business} />
      {business.description && (
        <p className="break-words whitespace-pre-line">{business.description}</p>
      )}

      {business.second_trade && business.second_trade_status === "pending" && (
        <SecondTradeDecision id={business.id} trade={business.second_trade.name} />
      )}

      <section className="grid gap-2">
        <h2 className="text-2xl">{t("contact")}</h2>
        <p className="break-words">
          {t("owner")}: {business.owner_name}, {business.owner_email}, {business.owner_phone}
        </p>
        <p>WhatsApp: {business.whatsapp_phone ?? t("none")}</p>
      </section>

      <section className="grid gap-3">
        <h2 className="text-2xl">{t("registrations")}</h2>
        {business.registrations.length === 0 && <p>{t("noRegistrations")}</p>}
        {business.registrations.map((item) => (
          <div key={item.id} className="grid gap-3 rounded-xl border p-4">
            <h3 className="font-heading text-lg font-bold">{names(item.type)}</h3>
            <p className="break-all">{t("number", { number: item.registration_number })}</p>
            <p>
              {t(`checks.${item.status}`)}
              {item.expires_on && `. ${t("expires", { date: formatDate(item.expires_on) })}`}
            </p>
            <RegistrationCheck id={item.id} />
          </div>
        ))}
      </section>

      <section className="grid gap-3">
        <h2 className="text-2xl">{t("services")}</h2>
        {business.services.length ? (
          <ServiceList services={business.services} />
        ) : (
          <p>{t("none")}</p>
        )}
      </section>

      <section className="grid gap-3">
        <h2 className="text-2xl">{t("hours")}</h2>
        <HoursTable hours={business.hours} />
      </section>

      <section className="grid gap-3">
        <h2 className="text-2xl">{t("photos")}</h2>
        {business.photos.length === 0 && <p>{t("none")}</p>}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          {business.photos.map((photo, index) => (
            <Photo
              key={photo.id}
              photo={photo}
              alt={`${t("photos")} ${index + 1}`}
              sizes="(min-width: 640px) 250px, 50vw"
              className="w-full rounded-lg"
            />
          ))}
        </div>
      </section>

      <BusinessDecision id={business.id} status={business.status} />
    </>
  );
}

export default async function ReviewPage({ params }: Props) {
  const t = await getTranslations("Admin");
  return (
    <div className="grid max-w-3xl gap-8">
      <Link
        href="/admin"
        className="inline-flex min-h-11 items-center justify-self-start text-primary underline"
      >
        {t("back")}
      </Link>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Review params={params} />
      </Suspense>
    </div>
  );
}
