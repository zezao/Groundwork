import { useEffect, useState } from "react";

import type { NodeRole } from "../../contracts";
import { cn } from "../../lib/cn";
import {
  ICON_OPTIONS,
  ROLE_LIBRARY,
  ROLE_META,
  rolePaletteTone,
  type ComponentOptions,
  type RoleCategory,
} from "../../lib/graph";
import { Button } from "../Button";
import { Text } from "../Text";
import { TextAreaField, TextField } from "../editor/Fields";
import { RoleGlyph } from "./RoleGlyph";

type CategoryFilter = RoleCategory | "all";

const CATEGORIES: Array<{ id: CategoryFilter; label: string }> = [
  { id: "all", label: "All" },
  { id: "compute", label: "Compute & Edge" },
  { id: "messaging", label: "Messaging" },
  { id: "storage", label: "Data & Storage" },
  { id: "custom", label: "Custom" },
];

const DEFAULT_ROLE = ROLE_LIBRARY.find((entry) => entry.role === "event_broker") ??
  ROLE_LIBRARY[0];

function CloseIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M6 6l12 12M18 6 6 18"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
      />
    </svg>
  );
}

function PlusIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M12 5v14M5 12h14"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
      />
    </svg>
  );
}

export interface ComponentPickerProps {
  open: boolean;
  onClose: () => void;
  onAdd: (role: NodeRole, options: ComponentOptions) => void;
}

export function ComponentPicker({ open, onClose, onAdd }: ComponentPickerProps) {
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState<CategoryFilter>("all");
  const [selectedRole, setSelectedRole] = useState<NodeRole>(DEFAULT_ROLE.role);
  const [customRoleName, setCustomRoleName] = useState("");
  const [label, setLabel] = useState(DEFAULT_ROLE.defaultLabel);
  const [technology, setTechnology] = useState("");
  const [subtitle, setSubtitle] = useState(DEFAULT_ROLE.subtitle);
  const [annotations, setAnnotations] = useState("");
  const [iconKey, setIconKey] = useState<string | null>(DEFAULT_ROLE.iconKey);

  useEffect(() => {
    if (!open) {
      return;
    }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) {
    return null;
  }

  const selectedEntry =
    ROLE_LIBRARY.find((entry) => entry.role === selectedRole) ?? DEFAULT_ROLE;
  const term = search.trim().toLowerCase();
  const visibleRoles = ROLE_LIBRARY.filter((entry) => {
    const matchesCategory =
      category === "all" || entry.category === category;
    const matchesSearch =
      term.length === 0 ||
      ROLE_META[entry.role].label.toLowerCase().includes(term) ||
      entry.subtitle.toLowerCase().includes(term);
    return matchesCategory && matchesSearch;
  });

  function selectRole(role: NodeRole): void {
    const entry = ROLE_LIBRARY.find((candidate) => candidate.role === role);
    if (entry === undefined) {
      return;
    }
    setSelectedRole(role);
    setLabel(entry.defaultLabel);
    setTechnology("");
    setSubtitle(entry.subtitle);
    setIconKey(entry.iconKey);
    if (role !== "custom") {
      setCustomRoleName("");
    }
  }

  function addComponent(): void {
    const customRole = customRoleName.trim();
    const displayLabel = label.trim() || selectedEntry.defaultLabel;
    onAdd(selectedRole, {
      customRoleName:
        selectedRole === "custom" ? customRole || displayLabel : undefined,
      label: displayLabel,
      technology: technology.trim() || null,
      subtitle: subtitle.trim() || null,
      iconKey,
      annotations: annotations
        .split("\n")
        .map((line) => line.trim())
        .filter((line) => line.length > 0),
    });
    onClose();
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-on-surface/40 p-6">
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Role-first component picker"
        className="flex max-h-[calc(100vh-3rem)] w-full max-w-5xl flex-col overflow-hidden rounded-xl border border-outline-variant bg-surface-container-lowest shadow-lg"
      >
        <div className="flex items-start justify-between gap-4 border-b border-outline-variant px-6 py-4">
          <div className="flex flex-col gap-1">
            <Text as="h2" variant="headline-sm" className="text-on-surface">
              Role-first component picker
            </Text>
            <Text variant="body-sm" className="text-on-surface-variant">
              Choose an architectural responsibility. Technology is optional.
            </Text>
          </div>
          <Button
            variant="ghost"
            size="sm"
            iconOnly
            aria-label="Close component picker"
            title="Close component picker"
            onClick={onClose}
          >
            <CloseIcon />
          </Button>
        </div>

        <div className="flex flex-col gap-3 border-b border-outline-variant px-6 py-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative max-w-sm flex-1">
            <svg
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              aria-hidden="true"
              className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant"
            >
              <circle cx="11" cy="11" r="7" stroke="currentColor" strokeWidth="1.8" />
              <path d="m16 16 4 4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
            </svg>
            <input
              type="text"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Filter roles or icons…"
              aria-label="Filter roles or icons"
              className="w-full rounded-full border border-outline-variant bg-surface-container-low py-1.5 pl-9 pr-3 font-body text-body-sm text-on-surface placeholder:text-on-surface-variant motion-state focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
            />
          </div>
          <div
            role="group"
            aria-label="Component role categories"
            className="flex flex-wrap items-center gap-1.5"
          >
            {CATEGORIES.map((entry) => {
              const active = category === entry.id;
              return (
                <button
                  key={entry.id}
                  type="button"
                  aria-pressed={active}
                  onClick={() => setCategory(entry.id)}
                  className={cn(
                    "inline-flex items-center rounded-full px-3 py-1 font-label text-label-sm motion-state focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary",
                    active
                      ? "bg-primary text-on-primary"
                      : "border border-outline-variant bg-surface-container-low text-on-surface-variant hover:border-primary",
                  )}
                >
                  {entry.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="grid min-h-0 flex-1 grid-cols-1 divide-y divide-outline-variant overflow-hidden lg:grid-cols-12 lg:divide-x lg:divide-y-0">
          <div className="flex min-h-0 flex-col gap-3 overflow-y-auto bg-surface-container-low p-6 lg:col-span-7">
            <div className="flex items-center justify-between gap-2">
              <Text as="h3" variant="label-md" className="uppercase tracking-wide text-on-surface-variant">
                Architectural roles ({visibleRoles.length})
              </Text>
              <span className="font-mono text-mono-sm text-on-surface-variant">
                Role first · Tech optional
              </span>
            </div>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              {visibleRoles.map((entry) => {
                const active = entry.role === selectedRole;
                return (
                  <button
                    key={entry.role}
                    type="button"
                    aria-pressed={active}
                    onClick={() => selectRole(entry.role)}
                    className={cn(
                      "flex items-start gap-2 rounded-lg bg-surface-container-lowest p-3 text-left motion-state focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary",
                      active
                        ? "border-2 border-primary shadow-sm"
                        : "border border-outline-variant hover:border-primary",
                    )}
                  >
                    <RoleGlyph
                      role={entry.role}
                      iconKey={entry.iconKey}
                      size={18}
                      className={cn("mt-0.5 shrink-0", rolePaletteTone(entry.role))}
                    />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-title text-title-sm text-on-surface">
                        {ROLE_META[entry.role].label}
                      </span>
                      <span className="block truncate font-mono text-mono-sm text-on-surface-variant">
                        {entry.subtitle}
                      </span>
                    </span>
                  </button>
                );
              })}
              {visibleRoles.length === 0 ? (
                <p className="col-span-full font-body text-body-sm text-on-surface-variant">
                  No roles match this filter.
                </p>
              ) : null}
            </div>
          </div>

          <div className="flex min-h-0 flex-col gap-3 overflow-y-auto bg-surface-container-lowest p-6 lg:col-span-5">
            <div className="flex flex-col gap-1">
              <Text as="h3" variant="label-sm" className="uppercase tracking-wide text-on-surface-variant">
                Canvas node preview
              </Text>
              <div className="drafting-grid flex items-center justify-center rounded-lg border border-outline-variant bg-surface-container-low p-4">
                <div className="w-56 rounded-lg border-2 border-primary bg-surface-container-lowest px-3 py-2 shadow-sm">
                  <div className="mb-1 flex items-center justify-between gap-1">
                    <span className="truncate font-mono text-[11px] font-bold uppercase tracking-wide text-primary">
                      {selectedRole === "custom"
                        ? customRoleName.trim() || "Custom"
                        : ROLE_META[selectedRole].label}
                    </span>
                    {technology.trim() ? (
                      <span className="max-w-[5rem] truncate rounded-sm border border-outline-variant bg-surface-container-low px-1.5 py-0.5 font-mono text-[11px] text-on-surface-variant">
                        {technology.trim()}
                      </span>
                    ) : null}
                  </div>
                  <div className="flex items-start gap-2">
                    <RoleGlyph
                      role={selectedRole}
                      iconKey={iconKey}
                      size={18}
                      className={cn("mt-0.5 shrink-0", rolePaletteTone(selectedRole))}
                    />
                    <div className="min-w-0 flex-1">
                      <div className="truncate font-title text-title-sm text-on-surface">
                        {label.trim() || selectedEntry.defaultLabel}
                      </div>
                      {subtitle.trim() ? (
                        <div className="truncate font-mono text-mono-sm text-on-surface-variant">
                          {subtitle.trim()}
                        </div>
                      ) : null}
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div className="flex flex-col gap-2">
              {selectedRole === "custom" ? (
                <TextField
                  label="Custom role name"
                  value={customRoleName}
                  onValueChange={setCustomRoleName}
                  placeholder="e.g. Tenant shard router"
                />
              ) : null}
              <TextField
                label="Display name"
                value={label}
                onValueChange={setLabel}
              />
              <TextField
                label="Technology"
                value={technology}
                onValueChange={setTechnology}
                optional
                placeholder="e.g. Kafka, PostgreSQL"
              />
              <TextField
                label="Subtitle / capacity"
                value={subtitle}
                onValueChange={setSubtitle}
                optional
                placeholder="SLA, capacity, or deployment note"
              />
              <TextAreaField
                label="Annotations"
                value={annotations}
                onValueChange={setAnnotations}
                optional
                rows={2}
                placeholder="One note per line"
              />
            </div>

            <div className="flex flex-col gap-1">
              <div className="flex items-center justify-between gap-2">
                <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
                  Icon
                </span>
                <span className="font-mono text-mono-sm text-primary">
                  {iconKey ?? "Role default"}
                </span>
              </div>
              <div className="grid grid-cols-6 gap-1">
                {ICON_OPTIONS.map((option) => {
                  const active = (option.value || null) === iconKey;
                  return (
                    <button
                      key={option.value || "default"}
                      type="button"
                      title={option.label}
                      aria-label={`Select icon ${option.label}`}
                      aria-pressed={active}
                      onClick={() =>
                        setIconKey(option.value === "" ? null : option.value)
                      }
                      className={cn(
                        "flex h-9 items-center justify-center rounded-md",
                        active
                          ? "bg-primary text-on-primary"
                          : "border border-outline-variant bg-surface-container-low text-on-surface hover:border-primary",
                      )}
                    >
                      <RoleGlyph
                        role={selectedRole}
                        iconKey={option.value || null}
                        size={16}
                      />
                    </button>
                  );
                })}
              </div>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-outline-variant bg-surface-container-low px-6 py-3">
          <span className="font-mono text-mono-sm text-on-surface-variant">
            Role-first GraphDocument contract · Technology optional
          </span>
          <div className="flex items-center gap-2">
            <Button variant="secondary" onClick={onClose}>
              Cancel
            </Button>
            <Button
              onClick={addComponent}
              disabled={selectedRole === "custom" && customRoleName.trim().length === 0}
            >
              <PlusIcon />
              Add to canvas
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
