import { useState } from "react";

import type { NodeRole } from "../../contracts";
import { cn } from "../../lib/cn";
import { PALETTE_ROLES, ROLE_META } from "../../lib/graph";
import { Button } from "../Button";
import { TextField } from "../editor/Fields";
import { RoleGlyph } from "./RoleGlyph";

export interface RolePaletteProps {
  onAdd: (
    role: NodeRole,
    custom?: { customRoleName: string; label: string },
  ) => void;
  className?: string;
}

export function RolePalette({ onAdd, className }: RolePaletteProps) {
  const [open, setOpen] = useState(true);
  const [customOpen, setCustomOpen] = useState(false);
  const [customRoleName, setCustomRoleName] = useState("");
  const [customLabel, setCustomLabel] = useState("");

  function addCustom(): void {
    const roleName = customRoleName.trim();
    if (roleName.length === 0) {
      return;
    }
    onAdd("custom", {
      customRoleName: roleName,
      label: customLabel.trim() || roleName,
    });
    setCustomRoleName("");
    setCustomLabel("");
    setCustomOpen(false);
  }

  return (
    <section
      aria-label="Component palette"
      className={cn(
        "w-60 rounded-lg border border-outline-variant bg-surface-container-lowest shadow-sm",
        className,
      )}
    >
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((current) => !current)}
        className="flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2 text-left font-label text-label-sm uppercase tracking-wide text-on-surface-variant motion-state hover:text-on-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
      >
        <span>Add component</span>
        <svg
          width="12"
          height="12"
          viewBox="0 0 24 24"
          fill="none"
          aria-hidden="true"
          className={cn("motion-state", open ? "rotate-180" : undefined)}
        >
          <path
            d="m6 9 6 6 6-6"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      </button>

      {open ? (
        <div className="flex max-h-[22rem] flex-col gap-2 overflow-y-auto border-t border-outline-variant p-2">
          <div className="grid grid-cols-2 gap-1.5">
            {PALETTE_ROLES.map((role) => (
              <button
                key={role}
                type="button"
                onClick={() => onAdd(role)}
                className="flex items-center gap-1.5 rounded-md border border-outline-variant bg-surface-container-low px-2 py-1.5 text-left font-label text-label-sm text-on-surface motion-state hover:border-primary focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
              >
                <RoleGlyph role={role} size={14} className="shrink-0" />
                <span className="truncate uppercase tracking-wide">
                  {ROLE_META[role].label}
                </span>
              </button>
            ))}
          </div>

          <button
            type="button"
            aria-expanded={customOpen}
            onClick={() => setCustomOpen((current) => !current)}
            className="self-start rounded-md py-0.5 font-label text-label-sm text-primary motion-state hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          >
            {customOpen ? "Hide custom component" : "Custom component…"}
          </button>

          {customOpen ? (
            <div className="flex flex-col gap-2 rounded-md border border-outline-variant bg-surface-container-low p-2">
              <TextField
                label="Custom role"
                value={customRoleName}
                onValueChange={setCustomRoleName}
                placeholder="e.g. Image processor"
              />
              <TextField
                label="Display label"
                value={customLabel}
                onValueChange={setCustomLabel}
                optional
                placeholder="Defaults to the role name"
              />
              <Button
                size="sm"
                className="self-start"
                disabled={customRoleName.trim().length === 0}
                onClick={addCustom}
              >
                Add custom component
              </Button>
            </div>
          ) : null}
        </div>
      ) : null}
    </section>
  );
}
