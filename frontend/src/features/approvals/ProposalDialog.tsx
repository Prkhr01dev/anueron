import type { ReactNode } from "react";
import { Button } from "../../components/Button.tsx";
import { Dialog } from "../../components/Dialog.tsx";
import { Form } from "../../components/Form.tsx";
import { ErrorNotice, Notice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";
import type { useProposalChange } from "./useProposalChange.ts";

const { approvals, common } = strings;

interface ProposalDialogProps {
  title: string;
  /** Names the action on the button that sends it. */
  confirm: string;
  change: ReturnType<typeof useProposalChange>;
  onClose: () => void;
  children: ReactNode;
}

/** After a newer version was found, it stays open: what was typed is lost only when asked for. */
export function ProposalDialog({ title, confirm, change, onClose, children }: ProposalDialogProps) {
  const { submit, error, isStale, loadCurrent } = change;
  const isBusy = change.isBusy || loadCurrent.isBusy;
  return (
    <Dialog title={title} onClose={onClose} isBusy={isBusy}>
      <Form
        error={isStale ? null : error}
        onSubmit={() => {
          if (!isStale) submit();
        }}
      >
        {children}
        {isStale && <Notice tone="danger">{approvals.stale}</Notice>}
        <ErrorNotice error={loadCurrent.error} />
        <div className="actions">
          {isStale ? (
            <Button look="dark" isBusy={isBusy} onClick={() => loadCurrent.submit()}>
              {approvals.loadCurrent}
            </Button>
          ) : (
            <Button type="submit" look="dark" isBusy={isBusy}>
              {confirm}
            </Button>
          )}
          <Button isBusy={isBusy} onClick={onClose}>
            {common.cancel}
          </Button>
        </div>
      </Form>
    </Dialog>
  );
}
