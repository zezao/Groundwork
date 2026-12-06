import { useCallback, useMemo, useState } from "react";

import type { ArtifactRef } from "../contracts";
import {
  highlightFromArtifactRefs,
  NO_HIGHLIGHT,
  type CanvasHighlight,
} from "./graph";

export interface CanvasHighlightState {
  highlight: CanvasHighlight;
  setHighlight: (highlight: CanvasHighlight) => void;
  highlightRefs: (refs: ArtifactRef[]) => void;
  clear: () => void;
}

export function useCanvasHighlight(): CanvasHighlightState {
  const [highlight, setHighlight] = useState<CanvasHighlight>(NO_HIGHLIGHT);

  const highlightRefs = useCallback((refs: ArtifactRef[]) => {
    setHighlight(highlightFromArtifactRefs(refs));
  }, []);

  const clear = useCallback(() => {
    setHighlight(NO_HIGHLIGHT);
  }, []);

  return useMemo(
    () => ({ highlight, setHighlight, highlightRefs, clear }),
    [highlight, highlightRefs, clear],
  );
}
