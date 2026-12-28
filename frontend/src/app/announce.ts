const REGION = "announcer";

/** Screen readers read out whatever `announce` puts here, so it is on the page from the start. */
export const ANNOUNCER = { id: REGION, role: "status", className: "visually-hidden" } as const;

/**
 * Moves the focus to where a result is shown, because the button that was pressed has gone.
 * It waits until React has drawn the result and a closing dialog has given its focus back.
 */
export function moveFocus(id: string): void {
  afterDrawing(() => {
    const target = document.getElementById(id);
    target?.focus({ preventScroll: true });
    target?.scrollIntoView({ block: "nearest" });
  });
}

/** Reads out a result. With an ID, it also moves the focus there. */
export function announce(text: string, id?: string): void {
  const region = document.getElementById(REGION);
  // Emptied first: the same words twice in a row would otherwise not be read again.
  if (region) region.textContent = "";
  if (id) moveFocus(id);
  afterDrawing(() => {
    if (region) region.textContent = text;
  });
}

/** Until a dialog has closed, what is under it is silent for screen readers. */
export function afterDrawing(action: () => void): void {
  setTimeout(action, 50);
}
