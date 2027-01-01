import {
  Handle,
  Position,
  useUpdateNodeInternals,
  type NodeProps,
} from "@xyflow/react";
import { useEffect, useRef, useState } from "react";

import { cn } from "../../lib/cn";
import { displayRole, rolePaletteTone } from "../../lib/graph";
import {
  sourceHandleId,
  targetHandleId,
  type CanvasNode,
  type HandleSide,
  type PortHandle,
} from "./adapter";
import { useCanvasSpotlight } from "./canvasSpotlight";
import { HoverDetailsPopover } from "./HoverDetailsPopover";
import { RoleGlyph } from "./RoleGlyph";

const POSITIONS: Record<HandleSide, Position> = {
  left: Position.Left,
  right: Position.Right,
  top: Position.Top,
  bottom: Position.Bottom,
};

function portStyle(port: PortHandle): { top?: string; left?: string } {
  if (port.side === "left" || port.side === "right") {
    return { top: `${port.offset * 100}%` };
  }
  return { left: `${port.offset * 100}%` };
}

export function NodeCard({ id, data, selected }: NodeProps<CanvasNode>) {
  const { node, highlighted, ports } = data;
  const spotlight = useCanvasSpotlight();
  const dimmed = spotlight !== null && !spotlight.nodes.has(node.id);
  const updateNodeInternals = useUpdateNodeInternals();
  const [detailsOpen, setDetailsOpen] = useState(false);
  const portsKey = ports
    .map((port) => `${port.type}:${port.id}:${port.offset}`)
    .join("|");
  const previousPortsKey = useRef(portsKey);
  useEffect(() => {
    if (previousPortsKey.current === portsKey) {
      return;
    }
    previousPortsKey.current = portsKey;
    updateNodeInternals(id);
  }, [id, portsKey, updateNodeInternals]);
  const annotations = node.annotations
    .map((annotation) => annotation.trim())
    .filter((annotation) => annotation.length > 0);
  return (
    <div
      data-testid={`gw-node-${id}`}
      data-highlighted={highlighted ? "true" : undefined}
      data-dimmed={dimmed ? "true" : undefined}
      onMouseEnter={() => setDetailsOpen(true)}
      onMouseLeave={() => setDetailsOpen(false)}
      className={cn(
        "relative w-52 rounded-lg px-3 py-2 motion-state",
        /*
         * Dimmed cards blend into the canvas tone; 90% keeps all text at or
         * above the 4.5:1 contrast floor in both themes.
         */
        dimmed
          ? "bg-surface-container-low opacity-90"
          : "bg-surface-container-lowest",
        selected
          ? "border border-primary shadow-md ring-4 ring-primary/15"
          : highlighted
            ? "border border-info ring-2 ring-info/30"
            : "border border-outline-variant",
      )}
    >
      {ports.map((port) => (
        <Handle
          key={port.id}
          type={port.type}
          id={port.id}
          position={POSITIONS[port.side]}
          isConnectable={false}
          className="gw-handle gw-handle-hidden"
          style={portStyle(port)}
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
            selected ? "font-semibold text-primary" : "text-on-surface-variant",
          )}
        >
          {displayRole(node)}
        </span>
        {node.technology ? (
          <span className="line-clamp-2 max-w-full break-words rounded-sm border border-outline-variant bg-surface-container-low px-1.5 py-0.5 font-mono text-mono-sm text-on-surface">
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
      {detailsOpen && annotations.length > 0 ? (
        <HoverDetailsPopover
          sections={[{ label: "Notes", entries: annotations }]}
          className="bottom-full left-0 right-0 mb-2"
        />
      ) : null}
    </div>
  );
}
