import {
  useId,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { cn } from "../../lib/cn";
import { FieldLabel } from "./Fields";

export interface ComboboxOption {
  value: string;
  label: string;
  content?: ReactNode;
  triggerContent?: ReactNode;
  meta?: ReactNode;
  toneClass?: string;
}

export interface ComboboxProps {
  label: string;
  value: string;
  onValueChange: (value: string) => void;
  options: ComboboxOption[];
  searchable?: boolean;
  hideLabel?: boolean;
  disabled?: boolean;
  className?: string;
  variant?: "field" | "badge";
  placeholder?: string;
}

function Chevron({ open }: { open: boolean }) {
  return (
    <svg
      width="12"
      height="12"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      className={cn("shrink-0 text-primary motion-state", open ? "rotate-180" : undefined)}
    >
      <path
        d="m6 9 6 6 6-6"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

function CheckIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="m5 12.5 4.5 4.5L19 7"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function Combobox({
  label,
  value,
  onValueChange,
  options,
  searchable = false,
  hideLabel = false,
  disabled = false,
  className,
  variant = "field",
  placeholder = "Select…",
}: ComboboxProps) {
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const generatedId = useId();
  const listboxId = `${generatedId}-listbox`;
  const selected = options.find((option) => option.value === value);

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase();
    if (term.length === 0) {
      return options;
    }
    return options.filter((option) =>
      option.label.toLowerCase().includes(term),
    );
  }, [options, search]);

  function select(next: string): void {
    onValueChange(next);
    setOpen(false);
    setSearch("");
  }

  const isBadge = variant === "badge";

  return (
    <div className={cn("relative flex flex-col gap-1", className)}>
      {hideLabel ? null : <FieldLabel>{label}</FieldLabel>}
      <button
        type="button"
        aria-label={label}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listboxId : undefined}
        disabled={disabled}
        onClick={() => setOpen((current) => !current)}
        className={cn(
          "flex items-center justify-between gap-2 text-left motion-state focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-60",
          isBadge
            ? "shrink-0 rounded-sm px-1.5 py-0.5 font-mono text-mono-xs font-medium"
            : "w-full rounded-lg border bg-surface-container-lowest px-3 py-1.5 font-body text-body-sm text-on-surface",
          isBadge
            ? (selected?.toneClass ??
              "border border-outline-variant bg-surface-container text-on-surface-variant")
            : open
              ? "border-primary ring-2 ring-primary/15"
              : "border-outline-variant hover:border-primary",
          isBadge && open ? "ring-2 ring-primary/25" : undefined,
        )}
      >
        <span className="flex min-w-0 items-center gap-1.5">
          {selected?.triggerContent ??
            selected?.content ??
            selected?.label ??
            placeholder}
        </span>
        <Chevron open={open} />
      </button>

      {open ? (
        <>
          <div
            className="fixed inset-0 z-20"
            aria-hidden="true"
            onClick={() => {
              setOpen(false);
              setSearch("");
            }}
          />
          <div
            id={listboxId}
            role="listbox"
            aria-label={`${label} options`}
            className={cn(
              "absolute top-full z-30 mt-1 flex max-h-72 flex-col gap-0.5 overflow-y-auto rounded-lg border border-outline-variant bg-surface-container-lowest p-1.5 shadow-md",
              isBadge ? "left-0 w-44" : "inset-x-0",
            )}
          >
            {searchable ? (
              <div className="mb-0.5 flex items-center gap-1.5 rounded-sm border border-outline-variant bg-surface-container-low px-2 py-1">
                <svg
                  width="14"
                  height="14"
                  viewBox="0 0 24 24"
                  fill="none"
                  aria-hidden="true"
                  className="text-on-surface-variant"
                >
                  <circle cx="11" cy="11" r="7" stroke="currentColor" strokeWidth="1.8" />
                  <path
                    d="m16 16 4 4"
                    stroke="currentColor"
                    strokeWidth="1.8"
                    strokeLinecap="round"
                  />
                </svg>
                <input
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                  placeholder="Filter…"
                  aria-label={`Filter ${label.toLowerCase()}`}
                  className="w-full bg-transparent font-body text-[11px] text-on-surface placeholder:text-on-surface-variant focus:outline-none"
                />
              </div>
            ) : null}

            {filtered.length === 0 ? (
              <span className="px-2 py-1 font-body text-body-sm text-on-surface-variant">
                No matches.
              </span>
            ) : (
              filtered.map((option) => {
                const active = option.value === value;
                return (
                  <button
                    key={option.value}
                    type="button"
                    role="option"
                    aria-selected={active}
                    onClick={() => select(option.value)}
                    className={cn(
                      "flex items-center justify-between gap-2 rounded-sm px-2 py-1 text-left font-body text-body-sm motion-state",
                      active
                        ? "bg-primary/10 font-semibold text-primary"
                        : "text-on-surface hover:bg-surface-container-low",
                    )}
                  >
                    <span className="flex min-w-0 items-center gap-1.5">
                      {option.content ?? option.label}
                    </span>
                    {active ? (
                      <span className="text-primary">
                        <CheckIcon />
                      </span>
                    ) : (
                      option.meta ?? null
                    )}
                  </button>
                );
              })
            )}
          </div>
        </>
      ) : null}
    </div>
  );
}
