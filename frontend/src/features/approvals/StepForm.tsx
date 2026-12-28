import { useEffect, useRef, type ReactNode } from "react";
import { Button } from "../../components/Button.tsx";
import { ErrorNotice, Notice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";
import type { useProposalChange } from "./useProposalChange.ts";

const { approvals, common } = strings;

/** The form of the open step, for inputs that stand outside it. */
export const STEP_FORM = "request-step";
/** A double tap on Approve must not also press the button that takes its place. */
const DOUBLE_TAP_MS = 400;

interface StepFormProps {
  /** Names the action on the button that sends it. */
  confirm: string;
  change: ReturnType<typeof useProposalChange>;
  /** The confirming button takes the focus, unless a field does. */
  hasField?: boolean;
  /** What is shown could not be brought up to date, so it has to be loaded before it is sent. */
  isOld?: boolean;
  onSubmit?: () => void;
  onCancel: () => void;
  children: ReactNode;
}

/** After a newer version was found, it stays open: what was typed is lost only when asked for. */
export function StepForm({
  confirm,
  change,
  hasField = false,
  isOld = false,
  onSubmit,
  onCancel,
  children,
}: StepFormProps) {
  const { submit, isBusy, error, isStale, loadCurrent } = change;
  const mustLoad = isStale || isOld;
  const openedAt = useRef(0);
  useEffect(() => {
    openedAt.current = performance.now();
  }, []);
  return (
    <form
      id={STEP_FORM}
      className="decide asking"
      onSubmit={(event) => {
        event.preventDefault();
        if (!mustLoad) (onSubmit ?? submit)();
      }}
      onKeyDown={(event) => {
        // The Enter key that opened this question may still be held down.
        if (event.key === "Enter" && event.repeat) event.preventDefault();
      }}
    >
      {children}
      {isStale ? <Notice tone="danger">{approvals.stale}</Notice> : <ErrorNotice error={error} />}
      <ErrorNotice error={loadCurrent.error} />
      <Button isBusy={isBusy} onClick={onCancel}>
        {common.cancel}
        <kbd aria-hidden="true">Esc</kbd>
      </Button>
      {mustLoad ? (
        <Button look="dark" isBusy={isBusy} onClick={() => loadCurrent.submit()}>
          {approvals.loadCurrent}
        </Button>
      ) : (
        <Button
          type="submit"
          look="dark"
          isBusy={isBusy}
          autoFocus={!hasField}
          onClick={(event) => {
            const isTap = event.detail > 0;
            if (isTap && performance.now() - openedAt.current < DOUBLE_TAP_MS) {
              event.preventDefault();
            }
          }}
        >
          {confirm}
          <kbd aria-hidden="true">↵</kbd>
        </Button>
      )}
    </form>
  );
}
