import { useSyncExternalStore } from "react";
import { moveFocus } from "../app/announce.ts";
import { Link } from "../app/router.tsx";
import { Icon } from "./Icon.tsx";
import { PlainText } from "./PlainText.tsx";
import { toastStore } from "./toast.ts";

/** The words are hidden from screen readers, because `toast` has already read them out. */
export function ToastArea() {
  const toast = useSyncExternalStore(toastStore.subscribe, toastStore.current);
  if (!toast) return null;
  const { link } = toast;
  return (
    <div
      key={toast.id}
      className={link ? "toast linked" : "toast"}
      onAnimationEnd={({ animationName }) => {
        if (animationName === "toast-out") toastStore.hide();
      }}
      onClick={({ defaultPrevented }) => {
        // Only a link that was followed here prevents what the browser would do.
        if (!link || !defaultPrevented) return;
        toastStore.hide();
        moveFocus(link.focusId);
      }}
    >
      <Icon name={toast.icon} />
      <span className="toast-text" aria-hidden="true">
        <PlainText text={toast.text} />
      </span>
      {link && (
        <Link className="text-link" href={link.href}>
          {link.label}
        </Link>
      )}
    </div>
  );
}
