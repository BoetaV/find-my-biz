import type { Metadata } from "next";
import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { AdBalance } from "@/components/ad-balance";
import { PlanActions } from "@/components/plan-actions";
import { PlanForm } from "@/components/plan-form";
import { buttonVariants } from "@/components/ui/button";
import { publicApi, requireRole, sessionApi } from "@/lib/api/server";
import type { components } from "@/lib/api/schema";
import { formatDate, formatRand } from "@/lib/format";
import { cn } from "@/lib/utils";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("Billing"))("title") };
}

function Plan({ plan }: { plan: components["schemas"]["SubscriptionOut"] | null }) {
  const t = useTranslations("Billing");
  const tp = useTranslations("Plans");
  if (!plan) return <p>{t("free")}</p>;
  return (
    <>
      <p>
        <strong>{tp(`names.${plan.plan}`)}</strong>.{" "}
        {t("sum", {
          price: formatRand(plan.price_cents),
          ads: formatRand(plan.ad_budget_cents),
          total: formatRand(plan.price_cents + plan.ad_budget_cents),
        })}
      </p>
      <p>
        {plan.ends_on
          ? t("endsOn", { date: formatDate(plan.ends_on) })
          : t("nextInvoice", { date: formatDate(plan.next_invoice_on) })}
      </p>
      {plan.has_card && <p>{t("hasCard")}</p>}
      <PlanActions canCancel={plan.status === "active"} hasCard={plan.has_card} />
    </>
  );
}

async function Billing() {
  await requireRole("owner");
  const [billing, plans] = await Promise.all([
    (await sessionApi()).GET("/api/v1/owner/billing"),
    publicApi().GET("/api/v1/plans", { cache: "no-store" }),
  ]);
  if (billing.response.status === 404) redirect("/dashboard"); // no business yet
  if (!billing.data || !plans.data) throw new Error("Billing request failed");
  const { subscription, invoices, can_start, ad_money } = billing.data;
  const open = invoices.find(({ status }) => status === "open");
  const t = await getTranslations("Billing");
  const ti = await getTranslations("Invoice");
  return (
    <>
      {open && (
        <section
          className={cn(
            "grid justify-items-start gap-3 rounded-xl border-l-4 border-highlight bg-secondary p-5",
            open.is_overdue && "border-destructive",
          )}
        >
          <p className="font-semibold">
            {t(open.is_overdue ? "overdue" : "toPay", {
              total: formatRand(open.total_cents),
              date: formatDate(open.due_on),
            })}
          </p>
          {open.is_overdue && <p>{t("paused")}</p>}
          <Link href={`/dashboard/billing/${open.id}`} className={buttonVariants()}>
            {t("payInvoice", { number: open.reference })}
          </Link>
        </section>
      )}
      <section className="grid gap-3 rounded-xl border p-5">
        <h2 className="text-2xl">{t("yourPlan")}</h2>
        <Plan plan={subscription} />
      </section>
      <section className="grid gap-3 rounded-xl border p-5">
        <h2 className="text-2xl">{t("adMoney")}</h2>
        <AdBalance money={ad_money} />
        <p className="text-sm text-muted-foreground">{t("adMoneyHint")}</p>
      </section>
      {!open && (
        <section className="grid gap-3 rounded-xl border p-5">
          <h2 className="text-2xl">{t(subscription ? "changePlan" : "startPlan")}</h2>
          {can_start ? (
            // A new key resets the form after a change.
            <PlanForm
              key={`${subscription?.plan}-${subscription?.status}`}
              plans={plans.data}
              current={subscription}
            />
          ) : (
            <p>{t("notLive")}</p>
          )}
        </section>
      )}
      <section className="grid gap-3">
        <h2 className="text-2xl">{t("invoices")}</h2>
        {invoices.length === 0 && <p>{t("noInvoices")}</p>}
        <ul className="divide-y rounded-xl border empty:hidden">
          {invoices.map((invoice) => (
            <li key={invoice.id} className="flex flex-wrap items-center gap-x-4 px-4 py-2">
              <Link
                href={`/dashboard/billing/${invoice.id}`}
                className="inline-flex min-h-11 items-center text-primary underline"
              >
                {invoice.reference}
              </Link>
              <span>{formatDate(invoice.issued_on)}</span>
              <span className="font-semibold">{formatRand(invoice.total_cents)}</span>
              <span>{ti(`statuses.${invoice.is_overdue ? "overdue" : invoice.status}`)}</span>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

export default function BillingPage() {
  const t = useTranslations("Billing");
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
        <Billing />
      </Suspense>
    </div>
  );
}
