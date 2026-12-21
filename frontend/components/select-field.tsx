import type { ComponentProps } from "react";
import { Label } from "@/components/ui/label";

type Props = ComponentProps<"select"> & {
  id: string;
  label: string;
  hint?: string;
  error?: string;
  /** Or give the options as children. */
  options?: readonly (readonly [value: string, label: string])[];
};

export function SelectField({ id, label, hint, error, options, children, ...select }: Props) {
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ");
  return (
    <div className="grid content-start gap-2">
      <Label htmlFor={id} className="text-base">
        {label}
      </Label>
      {hint && (
        <p id={`${id}-hint`} className="text-sm text-muted-foreground">
          {hint}
        </p>
      )}
      <select
        id={id}
        aria-invalid={!!error}
        aria-describedby={describedBy || undefined}
        className="h-11 w-full rounded-lg border border-input bg-background px-3 text-base"
        {...select}
      >
        {children}
        {options?.map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
      {error && (
        <p id={`${id}-error`} className="text-sm font-medium text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
