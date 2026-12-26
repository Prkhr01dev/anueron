import { useState } from "react";
import { navigate } from "../../app/router.tsx";
import { remember, remembered } from "../../remembered.ts";
import { strings } from "../../strings/index.ts";

const { notice } = strings.alerts;

export type DeviceState = "off" | "on" | "blocked" | "unsupported";

function stateOf(isWanted: boolean): DeviceState {
  if (!("Notification" in window)) return "unsupported";
  if (Notification.permission === "denied") return "blocked";
  return isWanted && Notification.permission === "granted" ? "on" : "off";
}

/** The browser's own alerts. Each person turns them on for themselves on each device. */
export function useDeviceAlerts(userId: string) {
  const name = `device_alerts.${userId}`;
  const [state, setState] = useState(() => stateOf(remembered(name) === "on"));

  function set(isWanted: boolean): void {
    remember(name, isWanted ? "on" : "off");
    setState(stateOf(isWanted));
  }

  /** Only after a press of the button, because this makes the browser ask. */
  async function turnOn(): Promise<void> {
    if ((await Notification.requestPermission()) !== "granted") {
      set(false);
      return;
    }
    // Shows what they look like, and finds out whether this browser can show any.
    const canShow = showDeviceAlert(notice.ready, "alerts-on");
    set(canShow);
    if (!canShow) setState("unsupported");
  }

  return { state, turnOn, turnOff: () => set(false) };
}

/** `tag` keeps two open tabs from saying the same thing twice. False when it cannot be shown. */
export function showDeviceAlert(text: string, tag: string, href?: string): boolean {
  try {
    const shown = new Notification(strings.common.product, { body: text, tag });
    shown.onclick = () => {
      window.focus();
      if (href) navigate(href);
      shown.close();
    };
    return true;
  } catch (cause) {
    // Chrome on Android has the name but refuses to make one from a page.
    if (cause instanceof TypeError) return false;
    throw cause;
  }
}
