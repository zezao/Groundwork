import { Handle, Position, type NodeProps } from "@xyflow/react";

import { cn } from "../../lib/cn";
import { displayRole, rolePaletteTone } from "../../lib/graph";
import type { CanvasNode } from "./adapter";
import { RoleGlyph } from "./RoleGlyph";

export function NodeCard({ id, data, selected }: NodeProps<CanvasNode>) {
  const { node, highlighted } = data;
  return (
    <div
      data-testid={`gw-node-${id}`}
      data-highlighted={highlighted ? "true" : undefined}
      className={cn(
        "w-44 rounded-lg bg-surface-container-lowest px-3 py-2 motion-state",
        selected
          ? "border-2 border-primary shadow-md ring-4 ring-primary/15"
          : highlighted
            ? "border border-info ring-2 ring-info/30"
            : "border border-outline-variant",
      )}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="gw-handle"
        aria-label={`${node.label} input`}
      />
      <div className="flex items-center justify-between gap-1">
        <span
          className={cn(
            "truncate font-mono text-mono-sm uppercase tracking-wide",
            selected ? "font-bold text-primary" : "text-on-surface-variant",
          )}
        >
          {displayRole(node)}
        </span>
        {node.technology ? (
          <span className="max-w-[5.5rem] shrink-0 truncate rounded-sm border border-outline-variant bg-surface-container-low px-1.5 py-0.5 font-mono text-mono-sm text-on-surface">
            {node.technology}
          </span>
        ) : null}
      </div>
      <div className="mt-1 flex items-start gap-1.5">
        <RoleGlyph
          role={node.role}
          iconKey={node.icon_key}
          size={16}
          className={cn("mt-0.5 shrink-0", rolePaletteTone(node.role))}
        />
        <div className="min-w-0 flex-1">
          <div className="truncate font-title text-title-sm text-on-surface">
            {node.label}
          </div>
          {node.subtitle ? (
            <div className="mt-0.5 line-clamp-2 font-mono text-mono-sm text-on-surface-variant">
              {node.subtitle}
            </div>
          ) : null}
        </div>
      </div>
      <Handle
        type="source"
        position={Position.Right}
        className="gw-handle"
        aria-label={`${node.label} output`}
      />
    </div>
  );
}
