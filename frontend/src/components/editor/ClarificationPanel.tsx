import { useState, type FormEvent, type KeyboardEvent } from "react";

import type { ClarificationAnswer } from "../../lib/api";
import type { ClarificationBudget } from "../../lib/useWorkbench";
import { Badge } from "../Badge";
import { Button } from "../Button";
import { Text } from "../Text";
import { TextAreaField } from "./Fields";

const MAX_QUESTION_LENGTH = 2000;

export interface ClarificationPanelProps {
  clarifications: ClarificationAnswer[];
  budget: ClarificationBudget | null;
  asking: boolean;
  error: string | null;
  onAsk: (question: string) => Promise<boolean>;
  onRetry: () => Promise<boolean>;
}

function Exchange({ exchange }: { exchange: ClarificationAnswer }) {
  return (
    <li className="flex flex-col gap-1.5">
      <div className="flex flex-col gap-0.5">
        <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
          You asked
        </span>
        <Text variant="body-sm" className="text-on-surface">
          {exchange.question}
        </Text>
      </div>
      <div className="flex flex-col gap-1 border-l-2 border-primary-container pl-2.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="font-label text-label-sm uppercase tracking-wide text-on-surface-variant">
            Interviewer
          </span>
          {exchange.grounded ? (
            <Badge tone="neutral">Grounded</Badge>
          ) : (
            <Badge tone="neutral">Not specified</Badge>
          )}
        </div>
        <Text variant="body-sm" className="text-on-surface">
          {exchange.answer}
        </Text>
        {exchange.supporting_fact_ids.length > 0 ? (
          <div className="flex flex-wrap gap-1">
            {exchange.supporting_fact_ids.map((factId) => (
              <span
                key={factId}
                className="rounded-sm border border-outline-variant bg-surface-container-low px-1 font-mono text-mono-sm text-on-surface-variant"
              >
                {factId}
              </span>
            ))}
          </div>
        ) : null}
      </div>
    </li>
  );
}

/**
 * Phase 1 clarification panel. One question at a time, grounded answers from
 * the backend, a visible question budget, and a retryable error state.
 */
export function ClarificationPanel({
  clarifications,
  budget,
  asking,
  error,
  onAsk,
  onRetry,
}: ClarificationPanelProps) {
  const [draft, setDraft] = useState("");
  const used = budget ? budget.max - budget.remaining : clarifications.length;
  const max = budget?.max ?? 5;
  const remaining = budget?.remaining ?? Math.max(0, max - clarifications.length);
  const exhausted = remaining <= 0;

  async function submit(): Promise<void> {
    const question = draft.trim();
    if (question.length === 0 || asking || exhausted) {
      return;
    }
    const ok = await onAsk(question);
    if (ok) {
      setDraft("");
    }
  }

  function onSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    void submit();
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>): void {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void submit();
    }
  }

  return (
    <section
      aria-label="Clarifications"
      className="flex flex-col gap-2 border-b border-outline-variant pb-4"
    >
      <div className="flex items-center justify-between gap-2">
        <Text as="h2" variant="label-md" className="uppercase tracking-wide text-on-surface-variant">
          Clarifications
        </Text>
        <Badge tone={exhausted ? "warning" : "neutral"}>
          {used} / {max}
        </Badge>
      </div>

      {clarifications.length === 0 ? (
        <Text variant="body-sm" className="text-on-surface-variant">
          No clarifying questions yet. Answers are grounded in the problem facts.
        </Text>
      ) : (
        <ul className="flex flex-col gap-3">
          {clarifications.map((exchange) => (
            <Exchange key={exchange.id} exchange={exchange} />
          ))}
        </ul>
      )}

      {error ? (
        <div
          role="alert"
          className="flex flex-col gap-1.5 rounded-md border border-error-container bg-error-container px-2.5 py-2 text-on-error-container"
        >
          <Text variant="body-sm">{error}</Text>
          <Button variant="secondary" size="sm" onClick={() => void onRetry()}>
            Retry
          </Button>
        </div>
      ) : null}

      <form onSubmit={onSubmit} className="flex flex-col gap-1.5">
        <TextAreaField
          label="Clarifying question"
          hideLabel
          value={draft}
          onValueChange={setDraft}
          onKeyDown={onKeyDown}
          rows={2}
          maxLength={MAX_QUESTION_LENGTH}
          placeholder={
            exhausted
              ? "The five-question budget is exhausted."
              : "Ask the interviewer about the problem…"
          }
          disabled={exhausted || asking}
        />
        <div className="flex items-center justify-between gap-2">
          <Text variant="body-sm" className="text-on-surface-variant">
            Enter to ask · Shift+Enter for a new line
          </Text>
          <Button
            type="submit"
            size="sm"
            disabled={exhausted || asking || draft.trim().length === 0}
          >
            {asking ? "Asking…" : "Ask interviewer"}
          </Button>
        </div>
      </form>
    </section>
  );
}
