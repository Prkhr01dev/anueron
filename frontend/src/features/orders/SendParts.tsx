import { useEffect, useRef, type RefObject } from "react";
import { problemsOf } from "../../api/errors.ts";
import { Button } from "../../components/Button.tsx";
import { Notice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";
import { goToProblem } from "./goToProblem.ts";
import type { OrderCheck } from "./useOrderCheck.ts";

const { unknown } = strings.orders;

/** What is known after a request without an answer. */
export function CheckNotice({ check: { isUnknown, result } }: { check: OrderCheck }) {
  if (result === "not_saved") return <Notice>{unknown.notSaved}</Notice>;
  if (!isUnknown) return null;
  return <Notice tone="danger">{result === "failed" ? unknown.failed : unknown.text}</Notice>;
}

interface SendButtonProps {
  label: string;
  busyLabel: string;
  isBusy: boolean;
  check: OrderCheck;
}

/** Sends the form, or only looks at the order while nobody knows what became of the last try. */
export function SendButton({ label, busyLabel, isBusy, check }: SendButtonProps) {
  const isWaiting = isBusy || check.isChecking;
  const name = check.isUnknown ? unknown.check : label;
  // One button for both, so that the focus stays on it.
  return (
    <Button
      type={check.isUnknown ? "button" : "submit"}
      look="dark"
      isBusy={isWaiting}
      onClick={check.isUnknown ? check.ask : undefined}
    >
      <span className="waiting">
        <span className={isWaiting ? "unseen" : undefined}>{name}</span>
        {isWaiting && (
          <span>
            <i className="ring" />
            {check.isChecking ? unknown.checking : busyLabel}
          </span>
        )}
      </span>
    </Button>
  );
}

/** True when each reason stands beside its field, so that a notice would only repeat it. */
export function isAllBeside(error: Error | null, fields: readonly string[]): boolean {
  const paths = [...problemsOf(error).keys()];
  return paths.length > 0 && paths.every((path) => fields.includes(path));
}

/** A long form can have it out of sight. `result` is what a look at the order said since. */
export function useFirstProblem(
  error: Error | null,
  result: OrderCheck["result"],
): RefObject<HTMLDivElement | null> {
  const fields = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (error && fields.current) goToProblem(fields.current);
  }, [error, result]);
  return fields;
}
