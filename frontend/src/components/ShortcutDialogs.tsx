import {
  useEffect,
  useId,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { cn } from "../lib/cn";
import { Text } from "./Text";

function Modal({
  open,
  onClose,
  label,
  children,
}: {
  open: boolean;
  onClose: () => void;
  label: string;
  children: ReactNode;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!open) {
      return;
    }
    const first = containerRef.current?.querySelector<HTMLElement>(
      "input, button, [tabindex]:not([tabindex='-1'])",
    );
    first?.focus();
  }, [open]);

  useEffect(() => {
    if (!open) {
      return;
    }
    function onKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      }
    }
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) {
    return null;
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-inverse-surface/40 px-4 pt-24"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div
        ref={containerRef}
        role="dialog"
        aria-modal="true"
        aria-label={label}
        className="w-full max-w-lg rounded-lg border border-outline-variant bg-surface-container-lowest p-4 shadow-lg motion-surface-enter"
      >
        {children}
      </div>
    </div>
  );
}

export interface Command {
  id: string;
  label: string;
  hint?: string;
  run: () => void;
}

export function CommandPalette({
  open,
  onClose,
  commands,
}: {
  open: boolean;
  onClose: () => void;
  commands: Command[];
}) {
  const [query, setQuery] = useState("");
  const inputId = useId();

  useEffect(() => {
    if (open) {
      setQuery("");
    }
  }, [open]);

  const normalized = query.trim().toLowerCase();
  const filtered = commands.filter((command) =>
    command.label.toLowerCase().includes(normalized),
  );

  function run(command: Command | undefined): void {
    if (command === undefined) {
      return;
    }
    command.run();
    onClose();
  }

  return (
    <Modal open={open} onClose={onClose} label="Command palette">
      <Text as="h2" variant="title-sm" className="text-on-surface">
        Add or jump
      </Text>
      <input
        id={inputId}
        value={query}
        aria-label="Search commands"
        placeholder="Type a command…"
        onChange={(event) => setQuery(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter") {
            event.preventDefault();
            run(filtered[0]);
          }
        }}
        className="mt-2 w-full rounded-md border border-outline-variant bg-surface-container-lowest px-2.5 py-1.5 font-body text-body-sm text-on-surface placeholder:text-on-surface-variant focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary"
      />
      <ul className="mt-2 flex max-h-72 flex-col gap-0.5 overflow-y-auto">
        {filtered.length === 0 ? (
          <li className="px-2 py-1.5 font-body text-body-sm text-on-surface-variant">
            No matching command.
          </li>
        ) : (
          filtered.map((command) => (
            <li key={command.id}>
              <button
                type="button"
                onClick={() => run(command)}
                className="flex w-full items-center justify-between gap-3 rounded-md px-2 py-1.5 text-left font-body text-body-sm text-on-surface motion-state hover:bg-surface-container-low focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-primary"
              >
                <span>{command.label}</span>
                {command.hint ? (
                  <span className="shrink-0 font-mono text-mono-sm text-on-surface-variant">
                    {command.hint}
                  </span>
                ) : null}
              </button>
            </li>
          ))
        )}
      </ul>
    </Modal>
  );
}

const SHORTCUTS: Array<{ keys: string; description: string }> = [
  {
    keys: "⌘K / Ctrl K",
    description: "Open the command palette to add a component or artifact.",
  },
  {
    keys: "Backspace / Delete",
    description: "Remove the selected component or connection.",
  },
  { keys: "Enter", description: "Add the next row in a list." },
  { keys: "Tab / Shift+Tab", description: "Move between fields." },
  { keys: "Enter", description: "Ask the clarification question." },
  { keys: "Shift+Enter", description: "Add a new line in a clarification." },
  { keys: "?", description: "Show this shortcut map." },
  { keys: "Esc", description: "Close a dialog." },
];

export function ShortcutsDialog({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  return (
    <Modal open={open} onClose={onClose} label="Keyboard shortcuts">
      <div className="flex items-center justify-between gap-3">
        <Text as="h2" variant="title-sm" className="text-on-surface">
          Keyboard shortcuts
        </Text>
        <button
          type="button"
          onClick={onClose}
          className="rounded-md px-1 font-body text-body-sm text-on-surface-variant motion-state hover:text-on-surface focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        >
          Close
        </button>
      </div>
      <dl className="mt-2 flex flex-col gap-1.5">
        {SHORTCUTS.map((shortcut, index) => (
          <div
            key={`${shortcut.keys}-${index}`}
            className={cn("flex items-center justify-between gap-3")}
          >
            <dt className="rounded-sm border border-outline-variant bg-surface-container-low px-1.5 font-mono text-mono-sm text-on-surface">
              {shortcut.keys}
            </dt>
            <dd className="font-body text-body-sm text-on-surface-variant">
              {shortcut.description}
            </dd>
          </div>
        ))}
      </dl>
    </Modal>
  );
}
