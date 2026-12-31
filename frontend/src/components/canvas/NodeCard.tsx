import { Handle, Position, type NodeProps } from "@xyflow/react";

import { cn } from "../../lib/cn";
import { displayRole, rolePaletteTone } from "../../lib/graph";
import {
  sourceHandleId,
  targetHandleId,
  type CanvasNode,
  type HandleSide,
} from "./adapter";
import { PresenceGlyph } from "./PresenceGlyph";
import { RoleGlyph } from "./RoleGlyph";

const POSITIONS: Record<HandleSide, Position> = {
  left: Position.Left,
  right: Position.Right,
  top: Position.Top,
  bottom: Position.Bottom,
};

const HIDDEN_SOURCE_SIDES: HandleSide[] = ["left", "top", "bottom"];
const HIDDEN_TARGET_SIDES: HandleSide[] = ["right", "top", "bottom"];

export function NodeCard({ id, data, selected }: NodeProps<CanvasNode>) {
  const { node, highlighted } = data;
  const annotationCount = node.annotations.filter(
    (annotation) => annotation.trim().length > 0,
  ).length;
  const annotationLabel =
    annotationCount === 1 ? "1 annotation" : `${annotationCount} annotations`;
  return (
    <div
      data-testid={`gw-node-${id}`}
      data-highlighted={highlighted ? "true" : undefined}
      className={cn(
        "w-52 rounded-lg bg-surface-container-lowest px-3 py-2 motion-state",
        selected
          ? "border border-primary shadow-md ring-4 ring-primary/15"
          : highlighted
            ? "border border-info ring-2 ring-info/30"
            : "border border-outline-variant",
      )}
    >
      {HIDDEN_TARGET_SIDES.map((side) => (
        <Handle
          key={`target-${side}`}
          type="target"
          id={targetHandleId(side)}
          position={POSITIONS[side]}
          isConnectable={false}
          className="gw-handle gw-handle-hidden"
          aria-hidden="true"
        />
      ))}
      {HIDDEN_SOURCE_SIDES.map((side) => (
        <Handle
          key={`source-${side}`}
          type="source"
          id={sourceHandleId(side)}
          position={POSITIONS[side]}
          isConnectable={false}
          className="gw-handle gw-handle-hidden"
          aria-hidden="true"
        />
      ))}
      <Handle
        type="target"
        id={targetHandleId("left")}
        position={Position.Left}
        className="gw-handle"
        aria-label={`${node.label} input`}
      />
      <div className="flex flex-col items-start gap-1">
        <span
          className={cn(
            "line-clamp-2 break-words font-mono text-mono-sm uppercase tracking-wide",
            selected ? "font-bold text-primary" : "text-on-surface-variant",
          )}
        >
          {displayRole(node)}
        </span>
        {node.technology || annotationCount > 0 ? (
          <div className="flex max-w-full items-start gap-1">
            {node.technology ? (
              <span className="line-clamp-2 min-w-0 break-words rounded-sm border border-outline-variant bg-surface-container-low px-1.5 py-0.5 font-mono text-mono-sm text-on-surface">
                {node.technology}
              </span>
            ) : null}
            {annotationCount > 0 ? (
              <span
                className="inline-flex shrink-0 items-center gap-1 rounded-sm border border-outline-variant bg-surface-container-low px-1.5 py-0.5 font-mono text-mono-sm text-on-surface-variant"
                title={annotationLabel}
                aria-label={annotationLabel}
              >
                <PresenceGlyph kind="note" />
                {annotationCount}
              </span>
            ) : null}
          </div>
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
          <div className="line-clamp-2 break-words font-title text-title-sm text-on-surface">
            {node.label}
          </div>
        </div>
      </div>
      {node.subtitle ? (
        <div className="line-clamp-2 mt-0.5 break-words font-mono text-mono-sm text-on-surface-variant">
          {node.subtitle}
        </div>
      ) : null}
      <Handle
        type="source"
        id={sourceHandleId("right")}
        position={Position.Right}
        className="gw-handle"
        aria-label={`${node.label} output`}
      />
    </div>
  );
}
