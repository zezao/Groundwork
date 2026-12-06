import { Badge } from "./Badge";
import { Button } from "./Button";
import { Tabs } from "./Tabs";
import { Text } from "./Text";

function SectionLabel({ children }: { children: string }) {
  return (
    <Text as="h2" variant="label-md" className="uppercase tracking-wide text-on-surface-variant">
      {children}
    </Text>
  );
}

function EmptyNote({ children }: { children: string }) {
  return (
    <Text variant="body-sm" className="text-on-surface-variant">
      {children}
    </Text>
  );
}

function ScopePanel() {
  return (
    <div className="flex flex-col">
      <section className="flex flex-col gap-1 border-b border-outline-variant bg-surface-container px-4 py-3">
        <SectionLabel>Problem brief</SectionLabel>
        <EmptyNote>
          No problem selected. The brief appears here once a session starts.
        </EmptyNote>
      </section>

      <div className="flex flex-col gap-5 p-4">
        <section className="flex flex-col gap-2 border-b border-outline-variant pb-4">
          <div className="flex items-center justify-between gap-2">
            <SectionLabel>Clarifications</SectionLabel>
            <Badge tone="neutral">0 / 5</Badge>
          </div>
          <EmptyNote>No clarifying questions yet.</EmptyNote>
        </section>

        <section className="flex flex-col gap-2 border-b border-outline-variant pb-4">
          <SectionLabel>Functional requirements</SectionLabel>
          <EmptyNote>No functional requirements captured yet.</EmptyNote>
        </section>

        <section className="flex flex-col gap-2">
          <SectionLabel>NFR targets &amp; math</SectionLabel>
          <EmptyNote>No non-functional targets captured yet.</EmptyNote>
        </section>
      </div>
    </div>
  );
}

function SchemaPanel() {
  return (
    <div className="flex flex-col gap-5 p-4">
      <section className="flex flex-col gap-2 border-b border-outline-variant pb-4">
        <SectionLabel>Entities</SectionLabel>
        <EmptyNote>No entities yet.</EmptyNote>
      </section>
      <section className="flex flex-col gap-2">
        <SectionLabel>API contracts</SectionLabel>
        <EmptyNote>No API operations yet.</EmptyNote>
      </section>
    </div>
  );
}

export interface SpecDrawerProps {
  onCollapse: () => void;
}

/**
 * 420px collapsible Spec Drawer stub. Tabs and sections are in place; their
 * editors arrive with the workbench issue.
 */
export function SpecDrawer({ onCollapse }: SpecDrawerProps) {
  return (
    <aside
      aria-label="Spec drawer"
      className="flex w-[420px] shrink-0 flex-col border-r border-outline-variant bg-surface-container-lowest"
    >
      <Tabs
        label="Spec drawer sections"
        items={[
          { id: "scope", label: "Scope", content: <ScopePanel /> },
          { id: "schema", label: "Schema & API", content: <SchemaPanel /> },
        ]}
        trailing={
          <Button
            variant="ghost"
            size="sm"
            iconOnly
            aria-label="Collapse spec drawer"
            title="Collapse spec drawer"
            onClick={onCollapse}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <rect
                x="3"
                y="4"
                width="18"
                height="16"
                rx="2"
                stroke="currentColor"
                strokeWidth="1.8"
              />
              <path
                d="M9 4v16M15.5 9 12.5 12l3 3"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </Button>
        }
      />
    </aside>
  );
}
