import { useEffect, useState, type ReactNode } from "react";
import { ConfirmDialog } from "../components/ConfirmDialog.tsx";
import { strings } from "../strings/index.ts";
import { askBeforeLeaving } from "./router.tsx";

/**
 * Asks before typed work is lost. Render what it returns outside any form.
 * Reloading or closing the tab gets the browser's own question, the only one it allows there.
 */
export function useLeaveGuard(hasUnsavedWork: boolean): ReactNode {
  const [question, setQuestion] = useState<{ leave: () => void } | null>(null);
  useEffect(() => {
    if (!hasUnsavedWork) return;
    const onUnload = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", onUnload);
    const release = askBeforeLeaving((leave) => setQuestion({ leave }));
    return () => {
      window.removeEventListener("beforeunload", onUnload);
      release();
    };
  }, [hasUnsavedWork]);
  return (
    question && (
      <ConfirmDialog
        title={strings.shell.leaveTitle}
        text={strings.shell.leaveText}
        confirm={strings.shell.leave}
        send={() => Promise.resolve()}
        onSuccess={question.leave}
        onClose={() => setQuestion(null)}
      />
    )
  );
}
