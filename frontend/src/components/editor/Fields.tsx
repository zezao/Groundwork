import {
  useCallback,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";

import { cn } from "../../lib/cn";

const inputClasses =
  "w-full rounded-md border border-outline-variant bg-surface-container-lowest px-2.5 py-1.5 font-body text-body-sm text-on-surface placeholder:text-on-surface-variant motion-state focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-60";

export function FieldLabel({
  htmlFor,
  children,
  optional = false,
  className,
}: {
  htmlFor?: string;
  children: ReactNode;
  optional?: boolean;
  className?: string;
}) {
  return (
    <label
      htmlFor={htmlFor}
      className={cn(
        "font-label text-label-sm uppercase tracking-wide text-on-surface-variant",
        className,
      )}
    >
      {children}
      {optional ? (
        <span className="ml-1 font-body text-body-sm normal-case tracking-normal text-on-surface-variant">
          (optional)
        </span>
      ) : null}
    </label>
  );
}

export interface TextFieldProps
  extends Omit<InputHTMLAttributes<HTMLInputElement>, "onChange" | "value"> {
  label: string;
  value: string;
  onValueChange: (value: string) => void;
  optional?: boolean;
  hideLabel?: boolean;
  error?: string | null;
}

export function TextField({
  label,
  value,
  onValueChange,
  optional = false,
  hideLabel = false,
  error,
  className,
  id,
  ...props
}: TextFieldProps) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  return (
    <div className={cn("flex flex-col gap-1", className)}>
      {hideLabel ? null : (
        <FieldLabel htmlFor={inputId} optional={optional}>
          {label}
        </FieldLabel>
      )}
      <input
        id={inputId}
        value={value}
        aria-label={hideLabel ? label : undefined}
        aria-invalid={error ? true : undefined}
        onChange={(event) => onValueChange(event.target.value)}
        className={cn(inputClasses, error ? "border-error" : undefined)}
        {...props}
      />
      {error ? (
        <p className="font-body text-body-sm text-error" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

export interface TextAreaFieldProps
  extends Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, "onChange" | "value"> {
  label: string;
  value: string;
  onValueChange: (value: string) => void;
  optional?: boolean;
  hideLabel?: boolean;
  /**
   * Grow the field downwards so wrapped lines stay visible (spec §6.3 entry
   * ergonomics). Enabled by default; disable it for fixed-height fields.
   */
  autoGrow?: boolean;
}

export function TextAreaField({
  label,
  value,
  onValueChange,
  optional = false,
  hideLabel = false,
  autoGrow = true,
  className,
  rows = 2,
  id,
  ...props
}: TextAreaFieldProps) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const lastWidthRef = useRef(0);

  const fitHeight = useCallback(() => {
    const element = textareaRef.current;
    if (!autoGrow || element === null) {
      return;
    }
    element.style.height = "auto";
    if (element.scrollHeight > 0) {
      element.style.height = `${element.scrollHeight}px`;
    }
    lastWidthRef.current = element.offsetWidth;
  }, [autoGrow]);

  useLayoutEffect(() => {
    fitHeight();
  }, [fitHeight, value]);

  useEffect(() => {
    const element = textareaRef.current;
    if (!autoGrow || element === null || typeof ResizeObserver === "undefined") {
      return;
    }
    const observer = new ResizeObserver(() => {
      if (element.offsetWidth !== lastWidthRef.current) {
        fitHeight();
      }
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [autoGrow, fitHeight]);

  return (
    <div className={cn("flex flex-col gap-1", className)}>
      {hideLabel ? null : (
        <FieldLabel htmlFor={inputId} optional={optional}>
          {label}
        </FieldLabel>
      )}
      <textarea
        ref={textareaRef}
        id={inputId}
        value={value}
        rows={rows}
        aria-label={hideLabel ? label : undefined}
        onChange={(event) => onValueChange(event.target.value)}
        className={cn(
          inputClasses,
          autoGrow ? "resize-none overflow-hidden" : "resize-y",
        )}
        {...props}
      />
    </div>
  );
}

export interface SelectFieldProps
  extends Omit<SelectHTMLAttributes<HTMLSelectElement>, "onChange" | "value"> {
  label: string;
  value: string;
  onValueChange: (value: string) => void;
  options: Array<{ value: string; label: string }>;
  hideLabel?: boolean;
}

export function SelectField({
  label,
  value,
  onValueChange,
  options,
  hideLabel = false,
  className,
  id,
  ...props
}: SelectFieldProps) {
  const generatedId = useId();
  const inputId = id ?? generatedId;
  return (
    <div className={cn("flex flex-col gap-1", className)}>
      {hideLabel ? null : <FieldLabel htmlFor={inputId}>{label}</FieldLabel>}
      <select
        id={inputId}
        value={value}
        aria-label={hideLabel ? label : undefined}
        onChange={(event) => onValueChange(event.target.value)}
        className={inputClasses}
        {...props}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}

export interface DisclosureProps {
  summary: string;
  optional?: boolean;
  children: ReactNode;
  defaultOpen?: boolean;
  id?: string;
}

/**
 * Keyboard-operable expander used by the inspectors and editors. Optional
 * sections are collapsed by default (spec §6.8).
 */
export function Disclosure({
  summary,
  optional = false,
  children,
  defaultOpen = false,
  id,
}: DisclosureProps) {
  const generatedId = useId();
  const contentId = id ?? `${generatedId}-content`;
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="flex flex-col gap-2">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={open ? contentId : undefined}
        onClick={() => setOpen((current) => !current)}
        className={cn(
          "flex items-center gap-1.5 self-start rounded-full border px-3 py-1 font-label text-label-sm motion-state focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary",
          open
            ? "border-primary/40 bg-surface-container-low text-on-surface"
            : "border-outline-variant bg-surface-container-low text-on-surface-variant hover:border-primary hover:text-on-surface",
        )}
      >
        <svg
          width="12"
          height="12"
          viewBox="0 0 24 24"
          fill="none"
          aria-hidden="true"
          className={cn("motion-state text-primary", open ? "rotate-180" : undefined)}
        >
          <path
            d="m6 9 6 6 6-6"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
        {summary}
        {optional ? (
          <span className="font-normal text-on-surface-variant">
            (optional)
          </span>
        ) : null}
      </button>
      {open ? (
        <div
          id={contentId}
          className="ml-2 flex flex-col gap-2 border-l border-outline-variant/60 pl-3"
        >
          {children}
        </div>
      ) : null}
    </div>
  );
}
