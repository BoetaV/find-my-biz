"use client";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { FormField } from "@/components/form-field";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api/client";
import type { components } from "@/lib/api/schema";
import { centsToInput, formatRand, parseRand } from "@/lib/format";
import { useReady } from "@/lib/use-ready";
import { useSend } from "@/lib/use-send";

type Props = {
  plans: components["schemas"]["PlanOut"][];
  current: components["schemas"]["SubscriptionOut"] | null;
};

/** Starts a plan, or changes it from the next invoice on. */
export function PlanForm({ plans, current }: Props) {
  const t = useTranslations("Billing");
  const tp = useTranslations("Plans");
  const router = useRouter();
  const ready = useReady();
  const { busy, failure, send } = useSend();
  const minimum = (plan: string) => plans.find((item) => item.plan === plan)?.min_ad_cents ?? 0;
  const [plan, setPlan] = useState(current?.plan ?? "promote");
  const [amount, setAmount] = useState(
    centsToInput(current?.ad_budget_cents ?? minimum("promote")),
  );
  const [checked, setChecked] = useState(false);
  const [done, setDone] = useState(false);
  const cents = parseRand(amount);
  const enough = cents !== null && cents >= minimum(plan);
  const isActive = current?.status === "active";
  // Someone on this plan keeps the price they started with.
  const price =
    current?.plan === plan
      ? current.price_cents
      : (plans.find((item) => item.plan === plan)?.price_cents ?? 0);

  async function save(event: FormEvent) {
    event.preventDefault();
    setChecked(true);
    setDone(false);
    if (cents === null || !enough) return;
    const ok = await send(() =>
      api.POST("/api/v1/owner/subscription", { body: { plan, ad_budget_cents: cents } }),
    );
    setDone(ok);
    if (ok) router.refresh();
  }

  return (
    <form method="post" noValidate onSubmit={save}>
      <fieldset disabled={!ready} className="grid min-w-0 gap-5">
        <fieldset className="grid gap-3 sm:grid-cols-2">
          <legend className="mb-2 font-semibold">{t("choose")}</legend>
          {plans.map((item) => (
            <label
              key={item.plan}
              className="grid cursor-pointer content-start gap-1 rounded-xl border p-4 has-checked:border-primary has-checked:bg-secondary"
            >
              <span className="flex min-h-8 items-center gap-3 text-lg font-semibold">
                <input
                  type="radio"
                  name="plan"
                  value={item.plan}
                  checked={plan === item.plan}
                  onChange={() => {
                    setPlan(item.plan);
                    setDone(false);
                    if (cents === null || cents < item.min_ad_cents) {
                      setAmount(centsToInput(item.min_ad_cents));
                    }
                  }}
                  className="size-5 shrink-0 accent-primary"
                />
                {tp(`names.${item.plan}`)}
              </span>
              <span>{tp("perMonth", { price: formatRand(item.price_cents) })}</span>
              <span className="text-sm">{tp(`short.${item.plan}`)}</span>
            </label>
          ))}
        </fieldset>
        <FormField
          id="ad-money"
          label={t("adAmount")}
          hint={t("adAmountHint", { min: formatRand(minimum(plan)) })}
          inputMode="decimal"
          value={amount}
          onChange={(event) => {
            setAmount(event.target.value);
            setDone(false);
          }}
          error={
            checked && !enough ? t("adAmountError", { min: formatRand(minimum(plan)) }) : undefined
          }
        />
        {cents !== null && enough && (
          <p>
            {t("sum", {
              price: formatRand(price),
              ads: formatRand(cents),
              total: formatRand(price + cents),
            })}
          </p>
        )}
        <p className="text-sm">{current ? t("changeHint") : t("startHint")}</p>
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" disabled={busy}>
            {isActive ? t("saveChange") : current ? t("restart") : t("start")}
          </Button>
          <span role="status">{done && t("saved")}</span>
        </div>
        <p role="alert" className="font-medium text-destructive empty:hidden">
          {failure}
        </p>
      </fieldset>
    </form>
  );
}
