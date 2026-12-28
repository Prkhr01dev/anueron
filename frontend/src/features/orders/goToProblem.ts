/** Goes to the first refused field, or shows the notice on top that is about the whole form. */
export function goToProblem(fields: Pick<HTMLElement, "querySelector" | "closest">): void {
  const refused = fields.querySelector<HTMLElement>("[aria-invalid]");
  if (refused) {
    refused.focus();
    return;
  }
  // The focus stays on the button. In the middle, clear of the title and buttons that stay in place.
  const notice = fields.closest("form")?.querySelector(".notice");
  notice?.scrollIntoView({ block: "center" });
}
