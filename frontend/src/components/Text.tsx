import {
  createElement,
  type ElementType,
  type HTMLAttributes,
  type ReactNode,
} from "react";

import { cn } from "../lib/cn";

export type TextVariant =
  | "display-lg"
  | "headline-lg"
  | "headline-md"
  | "headline-sm"
  | "title-md"
  | "title-sm"
  | "body-lg"
  | "body-md"
  | "body-sm"
  | "label-lg"
  | "label-md"
  | "label-sm"
  | "mono-md"
  | "mono-sm"
  | "mono-xs";

const variantClasses: Record<TextVariant, string> = {
  "display-lg": "font-display text-display-lg",
  "headline-lg": "font-headline text-headline-lg",
  "headline-md": "font-headline text-headline-md",
  "headline-sm": "font-headline text-headline-sm",
  "title-md": "font-title text-title-md",
  "title-sm": "font-title text-title-sm",
  "body-lg": "font-body text-body-lg",
  "body-md": "font-body text-body-md",
  "body-sm": "font-body text-body-sm",
  "label-lg": "font-label text-label-lg",
  "label-md": "font-label text-label-md",
  "label-sm": "font-label text-label-sm",
  "mono-md": "font-mono text-mono-md",
  "mono-sm": "font-mono text-mono-sm",
  "mono-xs": "font-mono text-mono-xs",
};

const defaultElements: Partial<Record<TextVariant, ElementType>> = {
  "display-lg": "h1",
  "headline-lg": "h2",
  "headline-md": "h2",
  "headline-sm": "h3",
  "title-md": "h3",
  "title-sm": "h4",
};

export interface TextProps extends HTMLAttributes<HTMLElement> {
  variant?: TextVariant;
  as?: ElementType;
  children?: ReactNode;
}

/**
 * Renders one step of the design-system typography scale. Components choose a
 * semantic element with `as` when the default mapping is not appropriate.
 */
export function Text({
  variant = "body-md",
  as,
  className,
  ...props
}: TextProps) {
  const element = as ?? defaultElements[variant] ?? "p";
  return createElement(element, {
    className: cn(variantClasses[variant], className),
    ...props,
  });
}
