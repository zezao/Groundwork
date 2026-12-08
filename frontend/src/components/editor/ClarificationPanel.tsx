import { useState, type FormEvent, type KeyboardEvent } from "react";

import type { ClarificationAnswer } from "../../lib/api";
import type { ClarificationBudget } from "../../lib/useWorkbench";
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

function PlusIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <path
        d="M12 5v14M5 12h14"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
      />
    </svg>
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
  const [composerOpen, setComposerOpen] = useState(false);
  const used = budget ? budget.max - budget.remaining : clarifications.length;
  const max = budget?.max ?? 5;
  const remaining = budget?.remaining ?? Math.max(0, max - clarifications.length);
  const exhausted = remaining <= 0;
  const showComposer = composerOpen || clarifications.length === 0;

  async function submit(): Promise<void> {
    const question = draft.trim();
    if (question.length === 0 || asking || exhausted) {
      return;
    }
    const ok = await onAsk(question);
    if (ok) {
      setDraft("");
      setComposerOpen(false);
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
        <span className="rounded-full border border-outline-variant bg-surface-container-low px-2 py-0.5 font-mono text-mono-sm text-on-surface-variant">
          {used}/{max} asked
        </span>
      </div>

      {clarifications.length === 0 ? (
        <Text variant="body-sm" className="text-on-surface-variant">
          No clarifying questions yet. Answers are grounded in the problem facts.
        </Text>
      ) : (
        <ul className="flex flex-col gap-1.5">
          {clarifications.map((exchange) => (
            <li
              key={exchange.id}
              className="flex flex-col gap-0.5 border-l-2 border-outline-variant pl-2.5"
            >
              <div className="flex items-baseline gap-1">
                <span className="font-mono text-mono-sm text-on-surface-variant" aria-hidden="true">
                  Q
                </span>
                <p className="font-body text-body-sm text-on-surface">
                  {exchange.question}
                </p>
              </div>
              <div className="flex items-baseline gap-1">
                <span className="font-mono text-mono-sm text-on-surface-variant" aria-hidden="true">
                  A
                </span>
                <p className="font-body text-body-sm text-on-surface-variant">
                  {exchange.answer}
                </p>
              </div>
            </li>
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

      {showComposer ? (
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
            <div className="flex items-center gap-1.5">
              {clarifications.length > 0 ? (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setComposerOpen(false)}
                >
                  Cancel
                </Button>
              ) : null}
              <Button
                type="submit"
                size="sm"
                disabled={exhausted || asking || draft.trim().length === 0}
              >
                {asking ? "Asking…" : "Ask interviewer"}
              </Button>
            </div>
          </div>
        </form>
      ) : (
        <div>
          <button
            type="button"
            disabled={exhausted}
            onClick={() => setComposerOpen(true)}
            className="inline-flex items-center gap-1 rounded-full border border-outline-variant bg-surface-container-low px-2 py-1 font-label text-label-sm text-primary motion-state hover:border-primary focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-60"
          >
            <PlusIcon />
            Ask question
          </button>
        </div>
      )}
    </section>
  );
}
