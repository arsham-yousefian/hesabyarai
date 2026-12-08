import * as React from "react";
import { Search } from "lucide-react";

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  hint?: string;
  error?: string;
  leadingIcon?: React.ReactNode;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(function Input(
  { label, hint, error, leadingIcon, id, className = "", ...props }, ref
) {
  const generatedId = React.useId();
  const inputId = id || generatedId;
  return <div className="grid gap-1.5">
    {label && <label htmlFor={inputId} className="text-sm font-semibold text-ink">{label}</label>}
    <div className="relative">
      {leadingIcon && <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-muted">{leadingIcon}</span>}
      <input ref={ref} id={inputId} aria-invalid={Boolean(error)} aria-describedby={error ? `${inputId}-error` : hint ? `${inputId}-hint` : undefined}
        className={`h-10 w-full rounded-xl border bg-white px-3 text-sm text-ink outline-none transition placeholder:text-muted focus:border-brand-400 focus:ring-2 focus:ring-brand-100 disabled:cursor-not-allowed disabled:bg-surface-muted ${leadingIcon ? "pr-10" : ""} ${error ? "border-danger-400 focus:border-danger-500 focus:ring-danger-100" : "border-border-strong"} ${className}`}
        {...props} />
    </div>
    {error && <p id={`${inputId}-error`} className="text-xs text-danger-700">{error}</p>}
    {!error && hint && <p id={`${inputId}-hint`} className="text-xs text-muted">{hint}</p>}
  </div>;
});
