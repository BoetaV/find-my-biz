import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { Suspense } from "react";
import { BookingsOverview } from "@/components/bookings-overview";
import { BusinessSummary } from "@/components/business-summary";
import { MonthResults } from "@/components/month-results";
import { PhotoManager } from "@/components/photo-manager";
import { PictureManager } from "@/components/picture-manager";
import { SubmitListing } from "@/components/submit-listing";
import { buttonVariants } from "@/components/ui/button";
import { getOverview, getOwnBusiness, requireRole } from "@/lib/api/server";
import type { components } from "@/lib/api/schema";
import { siteUrl } from "@/lib/site";
import { cn } from "@/lib/utils";

type Business = components["schemas"]["OwnBusinessOut"];

const MISSING = {
  whatsapp: "missingWhatsapp",
  services: "missingServices",
  hours: "missingHours",
} as const;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Dashboard"))("title") };
}

function ListingStatus({ business }: { business: Business }) {
  const t = useTranslations("Dashboard");
  const link = `${siteUrl()}/b/${business.slug}`;
  return (
    <section className="grid gap-3 rounded-xl bg-secondary p-5">
      <h2 className="text-2xl">{t("statusHeading")}</h2>
      <p>{t(`${business.status}Body`)}</p>
      {business.status === "active" && (
        <Link href={`/b/${business.slug}`} className="font-semibold break-all text-primary underline">
          {link}
        </Link>
      )}
      {business.review_note && (
        <p className="border-l-4 border-highlight pl-3 break-words">
          {t("note", { note: business.review_note })}
        </p>
      )}
      {business.status === "draft" &&
        (business.missing.length > 0 ? (
          <div>
            <p>{t("missing")}</p>
            <ul className="list-disc pl-6">
              {business.missing.map((part) => (
                <li key={part}>{t(MISSING[part])}</li>
              ))}
            </ul>
          </div>
        ) : (
          <SubmitListing />
        ))}
    </section>
  );
}

async function OwnBusiness() {
  const user = await requireRole("owner");
  const t = await getTranslations("Dashboard");
  const business = await getOwnBusiness();
  const overview = business?.name_locked ? await getOverview() : null;
  return (
    <>
      <p className="text-lg break-words text-muted-foreground">
        {t("greeting", { name: user.name })}
      </p>
      {business ? (
        <>
          {overview && (
            <>
              <BookingsOverview {...overview} />
              <MonthResults results={overview.results} />
            </>
          )}
          <ListingStatus business={business} />
          <BusinessSummary business={business} />
          <Link
            href="/dashboard/profile"
            className={cn(buttonVariants({ variant: "outline" }), "justify-self-start")}
          >
            {t("edit")}
          </Link>
          <PictureManager business={business} />
          <PhotoManager photos={business.photos} />
        </>
      ) : (
        <div className="grid justify-items-start gap-4 rounded-xl bg-muted p-5">
          <p>{t("empty")}</p>
          <Link href="/dashboard/profile" className={buttonVariants()}>
            {t("start")}
          </Link>
        </div>
      )}
    </>
  );
}

export default function DashboardPage() {
  const t = useTranslations("Dashboard");
  return (
    <div className="grid gap-6">
      <h1 className="text-3xl">{t("title")}</h1>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <OwnBusiness />
      </Suspense>
    </div>
  );
}
