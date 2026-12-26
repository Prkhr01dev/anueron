/**
 * Browsers tell only the dialog itself that it is cancelled or closed. React also tells every
 * dialog that it is drawn in, such as the drawer under a question.
 */
export function isOwnEvent({ target, currentTarget }: Pick<Event, "target" | "currentTarget">) {
  return target === currentTarget;
}
