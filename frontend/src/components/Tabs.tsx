import {
  useId,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";

import { cn } from "../lib/cn";

export interface TabItem {
  id: string;
  label: ReactNode;
  icon?: ReactNode;
  content: ReactNode;
}

export interface TabsProps {
  items: TabItem[];
  /** Accessible name for the tab list. */
  label: string;
  defaultValue?: string;
  /** Optional control rendered to the right of the tab list. */
  trailing?: ReactNode;
  className?: string;
}

/**
 * Horizontal tab set from the design system. Arrow keys, Home and End move
 * between tabs with a roving tabindex; the active panel is the only one in the
 * accessibility tree.
 */
export function Tabs({
  items,
  label,
  defaultValue,
  trailing,
  className,
}: TabsProps) {
  const baseId = useId();
  const [activeId, setActiveId] = useState(
    () => defaultValue ?? items[0]?.id ?? "",
  );
  const tabRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const activeIndex = items.findIndex((item) => item.id === activeId);

  function focusTab(index: number): void {
    if (items.length === 0) {
      return;
    }
    const item = items[(index + items.length) % items.length];
    if (item === undefined) {
      return;
    }
    setActiveId(item.id);
    tabRefs.current[item.id]?.focus();
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>): void {
    switch (event.key) {
      case "ArrowRight":
        event.preventDefault();
        focusTab(activeIndex + 1);
        break;
      case "ArrowLeft":
        event.preventDefault();
        focusTab(activeIndex - 1);
        break;
      case "Home":
        event.preventDefault();
        focusTab(0);
        break;
      case "End":
        event.preventDefault();
        focusTab(items.length - 1);
        break;
      default:
        break;
    }
  }

  return (
    <div className={cn("flex min-h-0 flex-1 flex-col", className)}>
      <div className="flex items-center justify-between gap-2 border-b border-outline-variant bg-surface-container-low px-4">
        <div
          role="tablist"
          aria-label={label}
          onKeyDown={onKeyDown}
          className="flex items-center gap-4"
        >
          {items.map((item) => {
            const selected = item.id === activeId;
            return (
              <button
                key={item.id}
                ref={(element) => {
                  tabRefs.current[item.id] = element;
                }}
                id={`${baseId}-tab-${item.id}`}
                type="button"
                role="tab"
                aria-selected={selected}
                aria-controls={`${baseId}-panel-${item.id}`}
                tabIndex={selected ? 0 : -1}
                onClick={() => setActiveId(item.id)}
                className={cn(
                  "flex items-center gap-1.5 border-b-2 py-2 font-label text-label-md motion-state focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary",
                  selected
                    ? "border-primary text-primary"
                    : "border-transparent text-on-surface-variant hover:text-on-surface",
                )}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            );
          })}
        </div>
        {trailing}
      </div>
      {items.map((item) => (
        <div
          key={item.id}
          id={`${baseId}-panel-${item.id}`}
          role="tabpanel"
          aria-labelledby={`${baseId}-tab-${item.id}`}
          tabIndex={0}
          hidden={item.id !== activeId}
          className="min-h-0 flex-1 overflow-y-auto focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-primary"
        >
          {item.content}
        </div>
      ))}
    </div>
  );
}
