import { useLocale } from "next-intl";
import type { ReactNode } from "react";
import { BookService, type Service } from "@/components/profile-services";
import { Photo } from "@/components/photo";
import { Price } from "@/components/price";
import { buttonVariants } from "@/components/ui/button";
import type { components } from "@/lib/api/schema";
import { languageOf } from "@/lib/languages";
import { serviceName } from "@/lib/service-names";
import { cn } from "@/lib/utils";

type Props = {
  /** The service that the owner wants to show large. It has a picture. */
  featured?: Service;
  /** Without one, a photo of their work. */
  photo?: components["schemas"]["PhotoOut"];
  photoAlt: string;
  bookAt?: string;
  children: ReactNode;
};

/** The curved blue field. Its lines follow the logo's arcs: sideways on a wide screen. */
function Field() {
  return (
    <>
      <svg
        className="absolute inset-0 size-full overflow-visible lg:hidden"
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        <path className="fill-chart-soft" d="M0 8Q55-5 100 3Q55-1 0 8Z" />
        <path className="fill-foreground" d="M0 12Q55-2 100 5Q55 3 0 12Z" />
        <path className="fill-primary" d="M0 15Q50 2 100 8V100H0Z" />
      </svg>
      <svg
        className="absolute inset-y-0 right-0 hidden h-full w-[55%] overflow-visible lg:block"
        viewBox="0 0 100 100"
        preserveAspectRatio="none"
        aria-hidden="true"
      >
        <path className="fill-chart-soft" d="M17 8Q-13 58 9 100Q-8 58 17 8Z" />
        <path className="fill-foreground" d="M25 0Q-10 54 15 100Q-3 54 25 0Z" />
        <path className="fill-primary" d="M32 0Q0 52 23 100H100V0Z" />
      </svg>
    </>
  );
}

export function ProfileHero({ featured, photo, photoAlt, bookAt, children }: Props) {
  const language = languageOf(useLocale());
  const picture = featured?.photo ?? photo;
  return (
    <header className="relative overflow-hidden">
      <div
        className={cn(
          "container-page grid gap-x-6",
          picture && "lg:min-h-140 lg:grid-cols-[minmax(0,46fr)_minmax(0,54fr)]",
        )}
      >
        <div
          className={cn(
            "relative z-1 grid content-center justify-items-start gap-4 py-7 md:py-12",
            picture ? "lg:max-w-[min(28.75rem,41vw)]" : "max-w-3xl",
          )}
        >
          {children}
        </div>
        {picture && (
          <div className="relative -mx-4 grid content-center gap-5 px-4 pt-14 pb-8 text-primary-foreground [--ring:var(--background)] sm:-mx-6 sm:px-6 lg:static lg:mx-0 lg:py-12 lg:pr-0 lg:pl-35">
            <Field />
            <Photo
              photo={picture}
              alt={featured ? "" : photoAlt}
              eager
              sizes="(min-width: 1024px) 460px, 100vw"
              className={cn(
                "relative w-full max-w-120 justify-self-center",
                featured ? "object-contain drop-shadow-2xl" : "aspect-4/3 rounded-lg object-cover",
              )}
            />
            {featured && (
              <div className="relative flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
                <p className="min-w-0 break-words">
                  {serviceName(language, featured.name)}
                  <span className="block font-heading text-3xl font-extrabold tracking-tight lg:text-4xl">
                    <Price {...featured} />
                  </span>
                </p>
                {bookAt && (
                  <BookService
                    service={featured}
                    slug={bookAt}
                    className={cn(buttonVariants({ variant: "outline" }), "border-transparent")}
                  />
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </header>
  );
}
