import type { ComponentProps } from "react";
import { Label } from "@/components/ui/label";

type Props = ComponentProps<"select"> & {
  id: string;
  label: string;
  error?: string;
  options: readonly (readonly [value: string, label: string])[];
};

export function SelectField({ id, label, error, options, ...select }: Props) {
  return (
    <div className="grid content-start gap-2">
      <Label htmlFor={id} className="text-base">
        {label}
      </Label>
      <select
        id={id}
        aria-invalid={!!error}
        aria-describedby={error ? `${id}-error` : undefined}
        className="h-11 w-full rounded-lg border border-input bg-background px-3 text-base"
        {...select}
      >
        {options.map(([value, text]) => (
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
