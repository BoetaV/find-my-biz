import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { Suspense } from "react";
import { AdBalance } from "@/components/ad-balance";
import {
  CorrectAdMoney,
  RecordTransfer,
  ResolvePayment,
  VoidInvoice,
} from "@/components/billing-tools";
import { DemoBadge } from "@/components/demo-badge";
import { buttonVariants } from "@/components/ui/button";
import { requireRole, sessionApi } from "@/lib/api/server";
import type { components } from "@/lib/api/schema";
import { formatDate, formatDay, formatRand } from "@/lib/format";
import { cn } from "@/lib/utils";

type Props = PageProps<"/[locale]/admin/billing">;
type Schemas = components["schemas"];
const FILTERS = ["open", "overdue", "paid", "void"] as const;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("AdminBilling"))("title") };
}

function ToCheck({ rows }: { rows: Schemas["ToCheckOut"] }) {
  const t = useTranslations("AdminBilling");
  if (rows.payments.length + rows.unknown_charges.length === 0) return null;
  return (
    <section className="grid gap-3 rounded-xl border-l-4 border-destructive bg-secondary p-5">
      <h2 className="text-2xl">{t("toCheck")}</h2>
      <ul className="grid gap-4">
        {rows.payments.map((row) => (
          <li key={row.id} className="grid gap-2 rounded-xl bg-background p-4">
            <p className="font-semibold break-words">
              {row.business_name}, {row.invoice_reference}: {formatRand(row.amount_cents)}{" "}
              {row.is_demo && <DemoBadge />}
            </p>
            <p>{t(`problems.${row.problem}`)}</p>
            <p className="text-sm break-words">
              {t("paymentLine", { date: formatDay(row.received_at), reference: row.reference })}
            </p>
            <ResolvePayment id={row.id} />
          </li>
        ))}
        {rows.unknown_charges.map((row) => (
          <li key={row.id} className="grid gap-2 rounded-xl bg-background p-4">
            <p className="font-semibold break-words">
              {row.billed_to}, {row.reference}: {formatRand(row.total_cents)}{" "}
              {row.is_demo && <DemoBadge />}
            </p>
            <p>{t("unknownCharge")}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}

function Invoice({ invoice }: { invoice: Schemas["AdminInvoiceOut"] }) {
  const t = useTranslations("AdminBilling");
  const ti = useTranslations("Invoice");
  return (
    <li className="grid gap-2 rounded-xl border p-4">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
        <h3 className="min-w-0 text-lg font-semibold break-words">
          {invoice.reference}: {invoice.billed_to}
        </h3>
        {invoice.is_demo && <DemoBadge />}
        <span className="rounded-sm bg-secondary px-2 py-0.5 text-sm">
          {ti(`statuses.${invoice.is_overdue ? "overdue" : invoice.status}`)}
        </span>
      </div>
      <p>
        {t("invoiceLine", {
          total: formatRand(invoice.total_cents),
          service: formatRand(invoice.service_cents),
          ads: formatRand(invoice.ad_cents),
        })}{" "}
        {ti("due", { date: formatDate(invoice.due_on) })}
      </p>
      {invoice.card_charge && <p>{t(`charges.${invoice.card_charge}`)}</p>}
      {invoice.status === "open" && (
        <div className="grid gap-2 sm:grid-cols-2 sm:items-start">
          <RecordTransfer id={invoice.id} total={formatRand(invoice.total_cents)} />
          <VoidInvoice id={invoice.id} />
        </div>
      )}
    </li>
  );
}

function Account({ account }: { account: Schemas["AccountOut"] }) {
  const t = useTranslations("AdminBilling");
  const tb = useTranslations("Billing");
  const tp = useTranslations("Plans");
  const plan = account.subscription;
  return (
    <li className="grid gap-3 rounded-xl border p-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        <h3 className="min-w-0 text-lg font-semibold break-words">{account.business_name}</h3>
        {account.is_demo && <DemoBadge />}
      </div>
      <p>
        {plan
          ? `${tp(`names.${plan.plan}`)}. ${
              plan.ends_on
                ? tb("endsOn", { date: formatDate(plan.ends_on) })
                : tb("nextInvoice", { date: formatDate(plan.next_invoice_on) })
            }`
          : t("noPlan")}
      </p>
      <AdBalance money={account.ad_money} />
      {account.ad_money.available_cents < 0 && (
        <p className="font-medium text-destructive">{t("overspent")}</p>
      )}
      <CorrectAdMoney id={account.business_id} />
    </li>
  );
}

async function Billing({ searchParams }: Pick<Props, "searchParams">) {
  await requireRole("admin");
  const asked = (await searchParams).show;
  const show = FILTERS.find((filter) => filter === asked) ?? "open";
  const client = await sessionApi();
  const [invoices, accounts, toCheck] = await Promise.all([
    client.GET("/api/v1/admin/invoices", { params: { query: { show, limit: 100 } } }),
    client.GET("/api/v1/admin/billing"),
    client.GET("/api/v1/admin/payments/to-check"),
  ]);
  if (!invoices.data || !accounts.data || !toCheck.data) throw new Error("Billing request failed");
  const t = await getTranslations("AdminBilling");
  const ti = await getTranslations("Invoice");
  return (
    <>
      <ToCheck rows={toCheck.data} />
      <section className="grid gap-4">
        <h2 className="text-2xl">{t("invoices")}</h2>
        <nav aria-label={t("filter")} className="flex flex-wrap gap-2">
          {FILTERS.map((filter) => (
            <Link
              key={filter}
              href={`/admin/billing?show=${filter}`}
              aria-current={filter === show ? "page" : undefined}
              className={cn(buttonVariants({ variant: filter === show ? "default" : "outline" }))}
            >
              {ti(`statuses.${filter}`)}
            </Link>
          ))}
        </nav>
        {invoices.data.items.length === 0 && <p>{t("noInvoices")}</p>}
        {invoices.data.total > invoices.data.items.length && (
          <p>
            {t("newestOnly", { count: invoices.data.items.length, total: invoices.data.total })}
          </p>
        )}
        <ul className="grid gap-3 empty:hidden">
          {invoices.data.items.map((invoice) => (
            <Invoice key={invoice.id} invoice={invoice} />
          ))}
        </ul>
      </section>
      <section className="grid gap-4">
        <h2 className="text-2xl">{t("accounts")}</h2>
        {accounts.data.length === 0 && <p>{t("noAccounts")}</p>}
        <ul className="grid gap-3 empty:hidden">
          {accounts.data.map((account) => (
            <Account key={account.business_id} account={account} />
          ))}
        </ul>
      </section>
    </>
  );
}

export default function AdminBillingPage({ searchParams }: Props) {
  const t = useTranslations("AdminBilling");
  return (
    <div className="grid max-w-3xl gap-8">
      <h1 className="text-3xl">{t("title")}</h1>
      <Suspense fallback={<p>{t("loading")}</p>}>
        <Billing searchParams={searchParams} />
      </Suspense>
    </div>
  );
}
