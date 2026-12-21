import { CalloutFee, Price } from "@/components/price";
import type { components } from "@/lib/api/schema";

export function ServiceList({ services }: { services: components["schemas"]["ServiceOut"][] }) {
  return (
    <ul className="divide-y rounded-xl border">
      {services.map((service) => (
        <li key={service.id} className="flex flex-wrap justify-between gap-x-6 gap-y-1 p-4">
          <span className="min-w-0 break-words">{service.name}</span>
          <span className="font-semibold">
            <Price {...service} />
          </span>
          {!!service.callout_fee_cents && (
            <span className="w-full text-sm text-muted-foreground">
              <CalloutFee {...service} />
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}
