import { useSubmit } from "../api/useSubmit.ts";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
import { Dialog } from "./Dialog.tsx";
import { Form } from "./Form.tsx";

interface ConfirmDialogProps {
  title: string;
  /** What will happen, and whether it can be undone. */
  text: string;
  /** Names the action, such as "Publish version 2". */
  confirm: string;
  send: () => Promise<unknown>;
  onSuccess: () => unknown;
  onError?: (error: Error) => unknown;
  onClose: () => void;
}

/** One action that needs a second, deliberate click. A refusal stays on screen. */
export function ConfirmDialog({
  title,
  text,
  confirm,
  send,
  onSuccess,
  onError,
  onClose,
}: ConfirmDialogProps) {
  const action = useSubmit({
    send,
    onSuccess: async () => {
      await onSuccess();
      onClose();
    },
    ...(onError && { onError }),
  });
  return (
    <Dialog title={title} isBusy={action.isBusy} onClose={onClose}>
      <Form error={action.error} onSubmit={() => action.submit()}>
        <p>{text}</p>
        <div className="actions">
          <Button type="submit" look="dark" isBusy={action.isBusy}>
            {confirm}
          </Button>
          <Button isBusy={action.isBusy} onClick={onClose}>
            {strings.common.cancel}
          </Button>
        </div>
      </Form>
    </Dialog>
  );
}
