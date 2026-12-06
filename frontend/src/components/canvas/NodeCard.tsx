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
        "w-44 rounded-md border bg-surface-container-lowest px-3 py-2 motion-state",
        selected
          ? "border-primary ring-2 ring-primary"
          : highlighted
            ? "border-info ring-2 ring-info"
            : "border-outline-variant",
      )}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="gw-handle"
        aria-label={`${node.label} input`}
      />
      <div className="flex items-center gap-1.5 text-on-surface-variant">
        <RoleGlyph role={node.role} iconKey={node.icon_key} size={14} />
        <span className="truncate font-label text-label-sm uppercase tracking-wide">
          {displayRole(node)}
        </span>
      </div>
      <div className="mt-0.5 truncate font-title text-title-sm text-on-surface">
        {node.label}
      </div>
      {node.technology ? (
        <div className="truncate font-mono text-mono-sm text-on-surface-variant">
          {node.technology}
        </div>
      ) : null}
      {node.subtitle ? (
        <div className="mt-0.5 line-clamp-2 font-body text-body-sm text-on-surface-variant">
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
