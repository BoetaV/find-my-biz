import type { ReactNode } from "react";

/** Label and value pairs, given as dt and dd elements. */
export function DetailsList({ children }: { children: ReactNode }) {
  return (
    <dl className="rounded-xl border p-4 sm:grid sm:grid-cols-[auto_1fr] sm:gap-x-6 sm:gap-y-3 [&_dd]:min-w-0 [&_dd]:break-words [&_dt]:text-muted-foreground max-sm:[&_dt:not(:first-child)]:mt-3">
      {children}
    </dl>
  );
}
