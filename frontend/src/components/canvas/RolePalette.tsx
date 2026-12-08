import { useState } from "react";

import type { NodeRole } from "../../contracts";
import { cn } from "../../lib/cn";
import {
  QUICK_ROLES,
  ROLE_META,
  rolePaletteTone,
  type ComponentOptions,
} from "../../lib/graph";
import { ComponentPicker } from "./ComponentPicker";
import { RoleGlyph } from "./RoleGlyph";

export interface RolePaletteProps {
  onAdd: (role: NodeRole, options?: ComponentOptions) => void;
  className?: string;
}

export function RolePalette({ onAdd, className }: RolePaletteProps) {
  const [pickerOpen, setPickerOpen] = useState(false);

  return (
    <>
      <section
        aria-label="Component palette"
        className={cn("relative", className)}
      >
        <div className="flex flex-wrap items-center gap-0.5 rounded-full border border-outline-variant bg-surface-container-lowest p-1 shadow-sm">
          {QUICK_ROLES.map((role) => (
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
            aria-haspopup="dialog"
            onClick={() => setPickerOpen(true)}
            className="flex items-center gap-1 rounded-full border border-primary/30 bg-surface-container px-2 py-1 font-label text-label-sm text-primary motion-state hover:border-primary focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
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
      </section>

      <ComponentPicker
        open={pickerOpen}
        onClose={() => setPickerOpen(false)}
        onAdd={onAdd}
      />
    </>
  );
}
