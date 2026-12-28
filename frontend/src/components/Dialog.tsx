import { useId, useLayoutEffect, useRef, type ReactNode } from "react";
import { strings } from "../strings/index.ts";
import { isOwnEvent } from "./dialogEvent.ts";
import { Icon } from "./Icon.tsx";

interface DialogProps {
  title: ReactNode;
  onClose: () => void;
  /** Escape does nothing while this is true, so an action's answer is always seen. */
  isBusy?: boolean;
  /** At the side instead of the middle. On phones both come up from the bottom. */
  look?: "dialog" | "drawer";
  children: ReactNode;
}

/** Open for as long as it is rendered. The browser keeps the focus inside and gives it back. */
export function Dialog({ title, onClose, isBusy = false, look = "dialog", children }: DialogProps) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useLayoutEffect(() => {
    const element = dialog.current;
    element?.showModal();
    // Not the first button: a held Enter key would press it.
    element?.focus();
    return () => element?.close();
  }, []);
  return (
    <dialog
      ref={dialog}
      tabIndex={-1}
      className={look}
      aria-labelledby={titleId}
      onCancel={(event) => {
        if (!isOwnEvent(event)) return;
        event.preventDefault();
        if (!isBusy) onClose();
      }}
      // Browsers let nobody hold a dialog open for ever: Escape pressed again closes it anyway.
      onClose={(event) => {
        const { currentTarget } = event;
        if (!isOwnEvent(event) || currentTarget.open) return;
        if (isBusy) currentTarget.showModal();
        else onClose();
      }}
    >
      <header className="dialog-head">
        <h2 id={titleId}>{title}</h2>
        <button
          type="button"
          className="dots"
          aria-label={strings.common.close}
          aria-disabled={isBusy || undefined}
          onClick={() => {
            if (!isBusy) onClose();
          }}
        >
          <Icon name="close" />
        </button>
      </header>
      <div className="dialog-body">{children}</div>
    </dialog>
  );
}
