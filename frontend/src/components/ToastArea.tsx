import { useSyncExternalStore } from "react";
import { Icon } from "./Icon.tsx";
import { toastStore } from "./toast.ts";

/** Hidden from screen readers, because `toast` has already read the text out. */
export function ToastArea() {
  const toast = useSyncExternalStore(toastStore.subscribe, toastStore.current);
  if (!toast) return null;
  return (
    <div
      key={toast.id}
      className="toast"
      aria-hidden="true"
      onAnimationEnd={({ animationName }) => {
        if (animationName === "toast-out") toastStore.hide();
      }}
    >
      <Icon name={toast.icon} />
      {toast.text}
    </div>
  );
}
