import { PlainText } from "./PlainText.tsx";

/**
 * Says beside a form that it worked, where a dialog covers the toasts and keeps screen readers from
 * them. Always drawn: only what changes inside is read out. Empty it before the next attempt.
 */
export function SavedNote({ text }: { text: string }) {
  return (
    <p className="saved-note" role="status">
      <PlainText text={text} />
    </p>
  );
}
