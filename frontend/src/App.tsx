import { useEffect, useState } from "react";

import { CanvasPane } from "./components/CanvasPane";
import { GateStrip } from "./components/GateStrip";
import { ShellHeader } from "./components/ShellHeader";
import { SpecDrawer } from "./components/SpecDrawer";
import { ViewportNotice } from "./components/ViewportNotice";
import {
  applyTheme,
  getInitialTheme,
  nextTheme,
  setStoredTheme,
  type Theme,
} from "./lib/theme";

export default function App() {
  const [theme, setTheme] = useState<Theme>(getInitialTheme);
  const [drawerOpen, setDrawerOpen] = useState(true);

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  function toggleTheme(): void {
    setTheme((current) => {
      const next = nextTheme(current);
      setStoredTheme(next);
      return next;
    });
  }

  return (
    <div className="flex min-h-screen flex-col bg-surface text-on-surface">
      <ViewportNotice />
      <ShellHeader theme={theme} onToggleTheme={toggleTheme} />
      <main className="flex min-h-0 flex-1">
        {drawerOpen ? <SpecDrawer onCollapse={() => setDrawerOpen(false)} /> : null}
        <CanvasPane
          drawerOpen={drawerOpen}
          onOpenDrawer={() => setDrawerOpen(true)}
        />
      </main>
      <GateStrip />
    </div>
  );
}
