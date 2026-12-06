import type {
  HTMLAttributes,
  TableHTMLAttributes,
  TdHTMLAttributes,
  ThHTMLAttributes,
} from "react";

import { cn } from "../lib/cn";

export type TableVariant = "standard" | "interactive" | "selectable";

export interface TableProps extends TableHTMLAttributes<HTMLTableElement> {
  variant?: TableVariant;
}

export function Table({ variant = "standard", className, ...props }: TableProps) {
  return (
    <div className="w-full overflow-x-auto border-y border-outline-variant">
      <table
        className={cn(
          "w-full border-collapse text-left font-body text-body-sm text-on-surface",
          className,
        )}
        data-variant={variant}
        {...props}
      />
    </div>
  );
}

export function THead({ className, ...props }: HTMLAttributes<HTMLTableSectionElement>) {
  return (
    <thead
      className={cn(
        "bg-surface-container-low font-label text-label-sm text-on-surface-variant",
        className,
      )}
      {...props}
    />
  );
}

export function TBody({ className, ...props }: HTMLAttributes<HTMLTableSectionElement>) {
  return <tbody className={cn("divide-y divide-outline-variant", className)} {...props} />;
}

export interface RowProps extends HTMLAttributes<HTMLTableRowElement> {
  interactive?: boolean;
  selected?: boolean;
}

export function TR({
  interactive = false,
  selected = false,
  className,
  ...props
}: RowProps) {
  return (
    <tr
      aria-selected={selected}
      className={cn(
        "motion-state",
        interactive &&
          "cursor-pointer hover:bg-surface-container-low focus-visible:bg-surface-container-low",
        selected && "bg-surface-container",
        className,
      )}
      {...props}
    />
  );
}

export function TH({ className, ...props }: ThHTMLAttributes<HTMLTableCellElement>) {
  return (
    <th
      scope="col"
      className={cn("px-3 py-2 font-label text-label-sm", className)}
      {...props}
    />
  );
}

export function TD({ className, ...props }: TdHTMLAttributes<HTMLTableCellElement>) {
  return <td className={cn("px-3 py-2 align-top", className)} {...props} />;
}
