import { useId, type ComponentProps } from "react";

interface Props extends ComponentProps<"input"> {
  label: string;
  hint?: string;
  error?: string;
}

/** A labelled input. Its hint and error are read out by screen readers together with it. */
export function Field({ label, hint, error, className = "", ...input }: Props) {
  const id = useId();
  const described = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ");
  return (
    <div className="grid gap-1">
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>
      {hint && (
        <p id={`${id}-hint`} className="text-soft text-sm">
          {hint}
        </p>
      )}
      <input
        {...input}
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={described || undefined}
        className={`border-field aria-invalid:border-danger min-h-12 w-full rounded-md border bg-white px-3 text-lg aria-invalid:border-2 ${className}`}
      />
      {error && (
        <p id={`${id}-error`} className="text-danger font-semibold">
          {error}
        </p>
      )}
    </div>
  );
}
