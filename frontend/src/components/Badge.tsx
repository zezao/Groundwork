import type { HTMLAttributes, ReactNode } from "react";

import { cn } from "../lib/cn";

export type BadgeTone =
  | "neutral"
  | "primary"
  | "success"
  | "warning"
  | "info"
  | "error";

const toneClasses: Record<BadgeTone, string> = {
  neutral:
    "border-outline-variant bg-surface-container-low text-on-surface-variant",
  primary:
    "border-transparent bg-primary-container text-on-primary-container",
  success:
    "border-transparent bg-success-container text-on-success-container",
  warning:
    "border-transparent bg-warning-container text-on-warning-container",
  info: "border-transparent bg-info-container text-on-info-container",
  error: "border-transparent bg-error-container text-on-error-container",
};

const dotClasses: Record<BadgeTone, string> = {
  neutral: "bg-outline",
  primary: "bg-primary",
  success: "bg-success",
  warning: "bg-warning",
  info: "bg-info",
  error: "bg-error",
};

/** Mono count pill used by the spec-drawer section headers. */
export function CountPill({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border border-outline-variant bg-surface-container-low px-2 py-0.5 font-mono text-mono-sm text-on-surface-variant",
        className,
      )}
    >
      {children}
    </span>
  );
}

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone;
  /** Render a leading status dot alongside the label. */
  dot?: boolean;
  /** Use the monospace status-pill type instead of the label type. */
  mono?: boolean;
}

export function Badge({
  tone = "neutral",
  dot = false,
  mono = false,
  className,
  children,
  ...props
}: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5",
        mono ? "font-mono text-mono-sm" : "font-label text-label-sm",
        toneClasses[tone],
        className,
      )}
      {...props}
    >
      {dot ? (
        <span
          aria-hidden="true"
          className={cn("inline-block h-2 w-2 rounded-full", dotClasses[tone])}
        />
      ) : null}
      {children}
    </span>
  );
}
