import { useLocale, useTranslations } from "next-intl";
import { BookButton } from "@/components/book-button";
import { DemoBadge } from "@/components/demo-badge";
import { Photo } from "@/components/photo";
import { Price } from "@/components/price";
import { AverageRating } from "@/components/rating";
import { VerifiedBadge } from "@/components/verified-badge";
import { WhatsappButton } from "@/components/whatsapp-button";
import type { components } from "@/lib/api/schema";
import { formatRand } from "@/lib/format";
import { languageOf } from "@/lib/languages";
import { Link } from "@/lib/navigation";
import { serviceName } from "@/lib/service-names";

const SHOWN_AREAS = 3;

export function BusinessCard({ business }: { business: components["schemas"]["BusinessCard"] }) {
  const t = useTranslations("Results");
  const language = languageOf(useLocale());
  const { service } = business;
  const shown = business.areas.slice(0, SHOWN_AREAS).join(", ");
  const more = business.areas.length - SHOWN_AREAS;
  return (
    <li className="grid grid-rows-[auto_1fr] overflow-hidden rounded-2xl border-2">
      {business.photo ? (
        <Photo
          photo={business.photo}
          alt=""
          sizes="(min-width: 1024px) 320px, (min-width: 640px) 50vw, 100vw"
          className="aspect-video w-full object-cover"
        />
      ) : business.logo ? (
        <Photo
          photo={business.logo}
          alt=""
          sizes="(min-width: 1024px) 320px, (min-width: 640px) 50vw, 100vw"
          className="aspect-video w-full object-contain p-6"
        />
      ) : (
        <div className="grid aspect-video place-items-center bg-muted text-sm text-muted-foreground">
          {t("noPhoto")}
        </div>
      )}
      <div className="flex min-w-0 flex-col items-start gap-3 p-4">
        <h2 className="max-w-full text-xl break-words">{business.name}</h2>
        {business.is_demo && <DemoBadge />}
        {business.rating && <AverageRating rating={business.rating} />}
        <p className="text-muted-foreground">
          {t("areas", {
            areas: more > 0 ? t("moreAreas", { areas: shown, count: more }) : shown,
          })}
        </p>
        {business.verified.map((item) => (
          <VerifiedBadge key={item.type} type={item.type} />
        ))}
        <p className="font-semibold">
          {service ? (
            <>
              {serviceName(language, service.name)}: <Price {...service} />
            </>
          ) : business.from_price_cents === null ? (
            t("quote")
          ) : (
            t("from", { price: formatRand(business.from_price_cents) })
          )}
        </p>
        <Link
          href={`/b/${business.slug}`}
          className="mt-auto inline-flex min-h-11 items-center text-primary underline"
        >
          {t("view")}
          <span className="sr-only">: {business.name}</span>
        </Link>
        <div className="flex w-full flex-wrap gap-2">
          <BookButton
            name={business.name}
            slug={business.slug}
            service={service?.id}
            className="flex-1"
          />
          {business.whatsapp_phone && (
            <WhatsappButton name={business.name} slug={business.slug} className="flex-1" />
          )}
        </div>
      </div>
    </li>
  );
}
