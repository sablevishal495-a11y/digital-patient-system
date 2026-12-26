import type { ComponentProps } from "react";

const STYLES = {
  primary: "bg-brand text-white hover:bg-brand-dark",
  secondary: "border border-field bg-white text-ink hover:bg-desk",
  quiet: "text-brand underline underline-offset-4 hover:text-brand-dark",
};

interface Props extends ComponentProps<"button"> {
  look?: keyof typeof STYLES;
  busy?: boolean;
}

/** A busy button stays focusable, but further clicks do nothing. */
export function Button({ look = "primary", busy = false, className = "", ...props }: Props) {
  return (
    <button
      type="button"
      {...props}
      aria-disabled={busy || undefined}
      onClick={busy ? (event) => event.preventDefault() : props.onClick}
      className={`min-h-11 rounded-md px-4 py-2 font-semibold aria-disabled:opacity-60 ${STYLES[look]} ${className}`}
    />
  );
}
