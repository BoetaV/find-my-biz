import { useLocale, useTranslations } from "next-intl";
import { CalloutFee, Price } from "@/components/price";
import type { components } from "@/lib/api/schema";
import { languageOf } from "@/lib/languages";
import { Link } from "@/lib/navigation";
import { serviceName } from "@/lib/service-names";

type Props = {
  services: components["schemas"]["ServiceOut"][];
  /** Adds a link to book each service. */
  bookAt?: string;
  otherJobs?: boolean;
};

const link = "inline-flex min-h-11 items-center text-primary underline";

export function ServiceList({ services, bookAt, otherJobs }: Props) {
  const t = useTranslations("Profile");
  const language = languageOf(useLocale());
  return (
    <ul className="divide-y rounded-xl border">
      {services.map((service) => {
        const name = serviceName(language, service.name);
        return (
          <li
            key={service.id}
            className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 p-4"
          >
            <span className="min-w-0 flex-1 basis-40 break-words">{name}</span>
            <span className="font-semibold">
              <Price {...service} />
            </span>
            {bookAt && (
              <Link
                href={`/b/${bookAt}/book?service=${service.id}`}
                aria-label={t("bookService", { service: name })}
                rel="nofollow"
                prefetch={false}
                className={link}
              >
                {t("book")}
              </Link>
            )}
            {!!service.callout_fee_cents && (
              <span className="w-full text-sm text-muted-foreground">
                <CalloutFee {...service} />
              </span>
            )}
          </li>
        );
      })}
      {bookAt && otherJobs && (
        <li className="flex flex-wrap items-center gap-x-3 p-4">
          {t("other")}
          <Link
            href={`/b/${bookAt}/book?service=other`}
            rel="nofollow"
            prefetch={false}
            className={link}
          >
            {t("otherLink")}
          </Link>
        </li>
      )}
    </ul>
  );
}
