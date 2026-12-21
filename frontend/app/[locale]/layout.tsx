import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getTranslations } from "next-intl/server";
import { Bricolage_Grotesque, Instrument_Sans } from "next/font/google";
import { languageOf, LANGUAGES, LOCALES } from "@/lib/languages";
import { siteUrl } from "@/lib/site";
import "../globals.css";

const bricolage = Bricolage_Grotesque({
  variable: "--font-bricolage",
  subsets: ["latin"],
});
const instrument = Instrument_Sans({
  variable: "--font-instrument",
  subsets: ["latin"],
});

export const generateStaticParams = () => LOCALES.map((locale) => ({ locale }));

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("Meta");
  const { openGraph } = LANGUAGES[languageOf(await getLocale())];
  return {
    metadataBase: new URL(siteUrl()),
    title: { default: t("title"), template: "%s | Khangela" },
    description: t("description"),
    openGraph: {
      type: "website",
      locale: openGraph,
      siteName: "Khangela",
      images: [{ url: "/opengraph-image", width: 1200, height: 630, alt: t("title") }],
    },
  };
}

export default async function RootLayout({ children }: LayoutProps<"/[locale]">) {
  return (
    <html lang={await getLocale()} className={`${bricolage.variable} ${instrument.variable}`}>
      <body className="flex min-h-dvh flex-col">
        <NextIntlClientProvider>{children}</NextIntlClientProvider>
      </body>
    </html>
  );
}
