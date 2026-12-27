import { useLocale, useTranslations } from "next-intl";
import { Photo } from "@/components/photo";
import { CalloutFee, Price } from "@/components/price";
import { buttonVariants } from "@/components/ui/button";
import type { components } from "@/lib/api/schema";
import { languageOf } from "@/lib/languages";
import { Link } from "@/lib/navigation";
import { serviceName } from "@/lib/service-names";
import { cn } from "@/lib/utils";

export type Service = components["schemas"]["ServiceOut"];
type Props = {
  services: Service[];
  /** Adds a button to book each service. */
  bookAt?: string;
};

export function BookService({
  service,
  slug,
  className,
}: {
  service: Service;
  slug: string;
  className?: string;
}) {
  const t = useTranslations("Profile");
  const name = serviceName(languageOf(useLocale()), service.name);
  return (
    <Link
      href={`/b/${slug}/book?service=${service.id}`}
      aria-label={t("bookService", { service: name })}
      rel="nofollow"
      prefetch={false}
      className={className}
    >
      {t("book")}
    </Link>
  );
}

/** Services with a picture stand in a row, like machines on a shop floor. */
export function ServiceShelf({ services, bookAt }: Props) {
  const language = languageOf(useLocale());
  return (
    <ul className="grid md:grid-cols-3 md:gap-x-12 md:gap-y-10">
      {services.map((service) => (
        <li
          key={service.id}
          className="grid grid-cols-[7rem_minmax(0,1fr)] items-center gap-4 border-b py-5 last:border-0 md:grid-cols-1 md:grid-rows-[15rem_auto] md:items-start md:gap-7 md:border-0 md:py-0"
        >
          {service.photo && (
            <Photo
              photo={service.photo}
              alt=""
              sizes="(min-width: 768px) 340px, 112px"
              className="max-h-28 w-full object-contain md:h-60 md:max-h-none md:object-bottom md:drop-shadow-lg"
            />
          )}
          <div className="grid justify-items-start gap-2">
            <h3 className="max-w-full text-lg leading-snug font-semibold break-words md:text-xl">
              {serviceName(language, service.name)}
            </h3>
            <p className="font-heading text-2xl font-extrabold tracking-tight md:text-3xl">
              <Price {...service} />
            </p>
            {!!service.callout_fee_cents && (
              <p className="text-sm text-muted-foreground">
                <CalloutFee {...service} />
              </p>
            )}
            {bookAt && (
              <BookService
                service={service}
                slug={bookAt}
                className={cn(buttonVariants({ variant: "highlight" }), "mt-1")}
              />
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}

const onDark = "inline-flex min-h-11 items-center underline";

/** The other services, as a list on a dark band. */
export function ServiceRows({ services, bookAt, otherJobs }: Props & { otherJobs?: boolean }) {
  const t = useTranslations("Profile");
  const language = languageOf(useLocale());
  return (
    <ul className="divide-y divide-on-dark-line border-y border-on-dark-line">
      {services.map((service) => (
        <li
          key={service.id}
          className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 py-4"
        >
          <span className="min-w-0 flex-1 basis-40 text-lg font-semibold break-words">
            {serviceName(language, service.name)}
          </span>
          <span className="font-semibold">
            <Price {...service} />
          </span>
          {bookAt && <BookService service={service} slug={bookAt} className={onDark} />}
          {!!service.callout_fee_cents && (
            <span className="w-full text-sm text-on-dark-soft">
              <CalloutFee {...service} />
            </span>
          )}
        </li>
      ))}
      {bookAt && otherJobs && (
        <li className="flex flex-wrap items-center gap-x-3 py-4">
          {t("other")}
          <Link
            href={`/b/${bookAt}/book?service=other`}
            rel="nofollow"
            prefetch={false}
            className={onDark}
          >
            {t("otherLink")}
          </Link>
        </li>
      )}
    </ul>
  );
}
