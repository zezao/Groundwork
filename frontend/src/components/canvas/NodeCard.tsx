import { Handle, Position, type NodeProps } from "@xyflow/react";

import { cn } from "../../lib/cn";
import { displayRole } from "../../lib/graph";
import type { CanvasNode } from "./adapter";
import { RoleGlyph } from "./RoleGlyph";

export function NodeCard({ id, data, selected }: NodeProps<CanvasNode>) {
  const { node, highlighted } = data;
  return (
    <div
      data-testid={`gw-node-${id}`}
      data-highlighted={highlighted ? "true" : undefined}
      className={cn(
        "rounded-md bg-surface-container-lowest px-3 py-2 motion-state",
        selected
          ? "w-48 border-2 border-primary shadow-md ring-4 ring-primary/20"
          : highlighted
            ? "w-44 border border-info ring-2 ring-info/30"
            : "w-44 border border-outline-variant",
      )}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="gw-handle"
        aria-label={`${node.label} input`}
      />
      <div className="flex items-center justify-between gap-1">
        <span className="truncate font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
          {displayRole(node)}
        </span>
        {node.technology ? (
          <span className="max-w-[5.5rem] shrink-0 truncate rounded-sm border border-outline-variant bg-surface-container-low px-1.5 py-0.5 font-mono text-mono-sm text-on-surface">
            {node.technology}
          </span>
        ) : null}
      </div>
      <div className="mt-0.5 flex items-center gap-1.5">
        <RoleGlyph
          role={node.role}
          iconKey={node.icon_key}
          size={16}
          className="shrink-0 text-primary"
        />
        <span className="truncate font-title text-title-sm text-on-surface">
          {node.label}
        </span>
      </div>
      {node.subtitle ? (
        <div className="mt-0.5 line-clamp-2 font-mono text-mono-sm text-on-surface-variant">
          {node.subtitle}
        </div>
      ) : null}
      <Handle
        type="source"
        position={Position.Right}
        className="gw-handle"
        aria-label={`${node.label} output`}
      />
    </div>
  );
}
