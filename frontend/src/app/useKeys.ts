import { useEffect, useRef } from "react";
import { remember, remembered } from "../remembered.ts";
import { createKeyReader, type Keys } from "./keys.ts";

const SETTING = "keys";
const layers: { current: Keys }[] = [];
const read = createKeyReader(layers);

/** Single keys can be turned off, because speech input may type them by accident (WCAG 2.1.4). */
export function areKeysOn(): boolean {
  return remembered(SETTING) !== "off";
}

export function turnKeys(isOn: boolean): void {
  remember(SETTING, isOn ? "on" : "off");
}

/** Shortcuts for as long as this is on the page. They are silent while somebody types. */
export function useKeys(keys: Keys): void {
  const latest = useRef(keys);
  useEffect(() => {
    latest.current = keys;
  });
  useEffect(() => {
    if (layers.length === 0) document.addEventListener("keydown", onKeyDown);
    layers.push(latest);
    return () => {
      layers.splice(layers.indexOf(latest), 1);
      if (layers.length === 0) document.removeEventListener("keydown", onKeyDown);
    };
  }, []);
}

function onKeyDown(event: KeyboardEvent): void {
  if (event.defaultPrevented || event.isComposing || !areKeysOn()) return;
  if (isTakenBy(event.target, event.key) || isSomethingOpen()) return;
  const action = read({
    key: event.key,
    at: event.timeStamp,
    hasModifier: event.metaKey || event.ctrlKey || event.altKey,
    hasShift: event.shiftKey,
  });
  if (!action) return;
  event.preventDefault();
  // Holding a key down goes on moving, but never opens or decides something again and again.
  if (event.repeat && !/^(j|k|Arrow\w+)$/i.test(event.key)) return;
  action();
}

/** Fields need every key, and the space bar presses whatever has the focus. */
function isTakenBy(target: EventTarget | null, key: string): boolean {
  if (!(target instanceof Element)) return false;
  const isTyping = target.matches(
    "input:not([type=checkbox], [type=radio]), textarea, select, [contenteditable]",
  );
  return isTyping || (key === " " && target.matches("button, summary, input"));
}

/** A dialog or a menu has keys of its own. */
function isSomethingOpen(): boolean {
  return document.querySelector("dialog[open], [popover]:popover-open") !== null;
}
