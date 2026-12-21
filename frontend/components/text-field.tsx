import type { ComponentProps } from "react";
import { Label } from "@/components/ui/label";

type Props = ComponentProps<"textarea"> & {
  id: string;
  label: string;
  hint?: string;
  error?: string;
};

export function TextField({ id, label, hint, error, ...textarea }: Props) {
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ");
  return (
    <div className="grid gap-2">
      <Label htmlFor={id} className="text-base">
        {label}
      </Label>
      {hint && (
        <p id={`${id}-hint`} className="text-sm text-muted-foreground">
          {hint}
        </p>
      )}
      <textarea
        id={id}
        rows={3}
        aria-invalid={!!error}
        aria-describedby={describedBy || undefined}
        className="w-full rounded-lg border border-input bg-background p-3 text-base"
        {...textarea}
      />
      {error && (
        <p id={`${id}-error`} className="text-sm font-medium text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}
