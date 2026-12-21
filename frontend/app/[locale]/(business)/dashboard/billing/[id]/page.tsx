import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";
import { PayOnline, PrintButton } from "@/components/pay-online";
import { requireRole, sessionApi } from "@/lib/api/server";
import type { components } from "@/lib/api/schema";
import { formatDate, formatDay, formatRand } from "@/lib/format";

type Props = PageProps<"/[locale]/dashboard/billing/[id]">;
type InvoiceDetail = components["schemas"]["InvoiceDetail"];

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Invoice"))("title") };
}

function Paper({ invoice }: { invoice: InvoiceDetail }) {
  const t = useTranslations("Invoice");
  const tp = useTranslations("Plans");
  const lines = [
    [t("service", { plan: tp(`names.${invoice.plan}`) }), invoice.service_cents],
    [t("ads"), invoice.ad_cents],
  ] as const;
  return (
    <article className="grid gap-5 rounded-xl border p-5 print:border-0 print:p-0">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl">{t("heading", { number: invoice.reference })}</h1>
          <p className="font-semibold">
            {t(`statuses.${invoice.is_overdue ? "overdue" : invoice.status}`)}
          </p>
        </div>
        <address className="min-w-0 break-words whitespace-pre-line not-italic">
          <strong>{invoice.seller_name}</strong>
          {invoice.seller_details && `\n${invoice.seller_details}`}
        </address>
      </div>
      <ul>
        <li className="break-words">{t("billedTo", { name: invoice.billed_to })}</li>
        <li>{t("issued", { date: formatDate(invoice.issued_on) })}</li>
        <li>{t("due", { date: formatDate(invoice.due_on) })}</li>
        <li>
          {t("period", {
            from: formatDate(invoice.period_start),
            to: formatDate(invoice.period_end),
          })}
        </li>
        {invoice.paid_at && <li>{t("paidOn", { date: formatDay(invoice.paid_at) })}</li>}
      </ul>
      <dl className="divide-y border-y">
        {lines.map(([label, cents]) => (
          <div key={label} className="flex justify-between gap-4 py-3">
            <dt className="min-w-0 break-words">{label}</dt>
            <dd>{formatRand(cents)}</dd>
          </div>
        ))}
        <div className="flex justify-between gap-4 py-3 text-lg font-bold">
          <dt>{t("total")}</dt>
          <dd>{formatRand(invoice.total_cents)}</dd>
        </div>
      </dl>
      <p className="text-sm">{t("noVat")}</p>
    </article>
  );
}

async function Invoice({ params, searchParams }: Props) {
  await requireRole("owner");
  const { data, response } = await (
    await sessionApi()
  ).GET("/api/v1/owner/invoices/{invoice_id}", {
    params: { path: { invoice_id: (await params).id } },
  });
  if (response.status === 404 || response.status === 422) notFound();
  if (!data) throw new Error("Invoice request failed");
  const { payment } = await searchParams;
  const t = await getTranslations("Invoice");
  const isOpen = data.status === "open";
  return (
    <>
      {payment === "done" && (
        <p role="status" className="rounded-xl bg-secondary p-5 print:hidden">
          {t(isOpen ? "confirming" : "thanks")}
        </p>
      )}
      {payment === "cancelled" && isOpen && (
        <p role="status" className="rounded-xl bg-secondary p-5 print:hidden">
          {t("notPaid")}
        </p>
      )}
      <Paper invoice={data} />
      {isOpen && data.card_charge === "started" && <p>{t("charging")}</p>}
      {isOpen && data.can_pay_online && data.card_charge !== "started" && (
        <section className="grid gap-3 rounded-xl border p-5 print:hidden">
          <h2 className="text-2xl">{t("payOnline")}</h2>
          <PayOnline invoiceId={data.id} total={formatRand(data.total_cents)} />
        </section>
      )}
      {isOpen && (
        <section className="grid gap-3 rounded-xl border p-5">
          <h2 className="text-2xl">{t("byBank")}</h2>
          <p className="break-words whitespace-pre-line">{data.bank_details || t("noBank")}</p>
          <p>{t("useReference", { number: data.reference })}</p>
        </section>
      )}
      <div>
        <PrintButton />
      </div>
    </>
  );
}

export default function InvoicePage(props: Props) {
  const t = useTranslations("Invoice");
  return (
    <div className="mx-auto grid w-full max-w-3xl gap-6">
      <Link
        href="/dashboard/billing"
        className="inline-flex min-h-11 items-center justify-self-start text-primary underline print:hidden"
      >
        {t("back")}
      </Link>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Invoice {...props} />
      </Suspense>
    </div>
  );
}
