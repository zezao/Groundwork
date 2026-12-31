import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { Badge } from "./Badge";
import { Button } from "./Button";
import { Table, TBody, TD, TH, THead, TR } from "./Table";
import { Tabs } from "./Tabs";
import { Text } from "./Text";

describe("shared components", () => {
  it("renders a Badge with a status dot and label", () => {
    render(<Badge tone="success" dot>PASS</Badge>);
    expect(screen.getByText("PASS")).toBeInTheDocument();
    expect(document.querySelector(".bg-success")).not.toBeNull();
  });

  it("renders the monospace text variants with their scale classes", () => {
    render(
      <>
        <Text variant="mono-xs">QPS</Text>
        <Text variant="mono-sm">sha256</Text>
        <Text variant="mono-md">/v1/orders</Text>
      </>,
    );

    expect(screen.getByText("QPS")).toHaveClass("font-mono", "text-mono-xs");
    expect(screen.getByText("sha256")).toHaveClass("font-mono", "text-mono-sm");
    expect(screen.getByText("/v1/orders")).toHaveClass(
      "font-mono",
      "text-mono-md",
    );
  });

  it("fires Button clicks and respects disabled", () => {
    const onClick = vi.fn();
    const { rerender } = render(<Button onClick={onClick}>Add entity</Button>);
    fireEvent.click(screen.getByRole("button", { name: "Add entity" }));
    expect(onClick).toHaveBeenCalledTimes(1);

    rerender(
      <Button onClick={onClick} disabled>
        Add entity
      </Button>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Add entity" }));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("switches Tabs panels by click and arrow keys", () => {
    render(
      <Tabs
        label="Spec drawer sections"
        items={[
          { id: "scope", label: "Scope", content: <p>Scope body</p> },
          { id: "schema", label: "Schema & API", content: <p>Schema body</p> },
        ]}
      />,
    );

    expect(screen.getByText("Scope body")).toBeVisible();
    expect(screen.queryByText("Schema body")).not.toBeVisible();

    fireEvent.click(screen.getByRole("tab", { name: "Schema & API" }));
    expect(screen.getByText("Schema body")).toBeVisible();

    const schemaTab = screen.getByRole("tab", { name: "Schema & API" });
    fireEvent.keyDown(schemaTab, { key: "ArrowLeft" });
    expect(screen.getByRole("tab", { name: "Scope" })).toHaveAttribute(
      "aria-selected",
      "true",
    );
  });

  it("renders interactive and selectable table rows", () => {
    render(
      <Table variant="selectable">
        <THead>
          <TR>
            <TH>Metric</TH>
            <TH>Target</TH>
          </TR>
        </THead>
        <TBody>
          <TR interactive selected>
            <TD>Fan-out p99</TD>
            <TD>120 ms</TD>
          </TR>
          <TR>
            <TD>Availability</TD>
            <TD>99.99%</TD>
          </TR>
        </TBody>
      </Table>,
    );

    const rows = screen.getAllByRole("row");
    expect(rows[1]).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("99.99%")).toBeInTheDocument();
  });
});
