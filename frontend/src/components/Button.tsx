import { forwardRef, type ButtonHTMLAttributes } from "react";

import { cn } from "../lib/cn";

export type ButtonVariant =
  | "primary"
  | "secondary"
  | "ghost"
  | "add"
  | "danger";
export type ButtonSize = "sm" | "md";

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    "bg-primary text-on-primary hover:bg-primary-container disabled:hover:bg-primary",
  secondary:
    "border border-outline-variant bg-surface-container-low text-on-surface hover:border-primary disabled:hover:border-outline-variant",
  ghost:
    "bg-transparent text-on-surface-variant hover:bg-surface-container hover:text-on-surface disabled:hover:bg-transparent",
  add:
    "border border-outline-variant bg-surface-container-low text-primary hover:border-primary disabled:hover:border-outline-variant",
  danger:
    "border border-error bg-surface-container-lowest text-error hover:border-error disabled:hover:border-error",
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: "px-2.5 py-1 font-label text-label-sm",
  md: "px-4 py-1.5 font-label text-label-md",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  /** Square icon-only button. Provide an accessible label via aria-label. */
  iconOnly?: boolean;
}

export type AddButtonProps = Omit<ButtonProps, "variant">;

/** Pill action with the blue text and leading plus used for add actions. */
export function AddButton({ children, ...props }: AddButtonProps) {
  return (
    <Button variant="add" {...props}>
      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
        <path
          d="M12 5v14M5 12h14"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
        />
      </svg>
      {children}
    </Button>
  );
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  function Button(
    {
      variant = "primary",
      size = "md",
      iconOnly = false,
      type = "button",
      className,
      ...props
    },
    ref,
  ) {
    return (
      <button
        ref={ref}
        type={type}
        className={cn(
          "inline-flex items-center justify-center gap-1.5 rounded-full motion-state focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-60",
          variantClasses[variant],
          iconOnly ? "h-7 w-7 p-0" : sizeClasses[size],
          className,
        )}
        {...props}
      />
    );
  },
);
