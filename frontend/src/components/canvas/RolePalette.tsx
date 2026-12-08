import { useState } from "react";

import type { NodeRole } from "../../contracts";
import { cn } from "../../lib/cn";
import { PALETTE_ROLES, ROLE_META, rolePaletteTone } from "../../lib/graph";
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
      className={cn("relative", className)}
    >
      <div className="flex flex-wrap items-center gap-1 rounded-full border border-outline-variant bg-surface-container-lowest p-1 shadow-sm">
        {PALETTE_ROLES.map((role) => (
          <button
            key={role}
            type="button"
            title={`Add a ${ROLE_META[role].label} component`}
            onClick={() => onAdd(role)}
            className="flex items-center gap-1 rounded-full px-2 py-1 font-label text-label-sm text-on-surface motion-state hover:bg-surface-container-low focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
          >
            <RoleGlyph
              role={role}
              size={14}
              className={cn("shrink-0", rolePaletteTone(role))}
            />
            <span>{ROLE_META[role].label}</span>
          </button>
        ))}

        <button
          type="button"
          aria-expanded={customOpen}
          onClick={() => setCustomOpen((current) => !current)}
          className={cn(
            "flex items-center gap-1 rounded-full border px-2 py-1 font-label text-label-sm motion-state focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary",
            customOpen
              ? "border-primary/30 bg-surface-container text-primary"
              : "border-transparent text-on-surface hover:bg-surface-container-low",
          )}
        >
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M12 5v14M5 12h14"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
            />
          </svg>
          All roles / custom
        </button>
      </div>

      {customOpen ? (
        <div className="absolute left-0 top-full z-20 mt-1 flex w-64 flex-col gap-2 rounded-lg border border-outline-variant bg-surface-container-lowest p-3 shadow-lg">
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
    </section>
  );
}
