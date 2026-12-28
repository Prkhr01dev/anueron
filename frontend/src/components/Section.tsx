import { useId, type ReactNode } from "react";

interface SectionProps {
  title: string;
  /** For a heading that `moveFocus` goes to. */
  headingId?: string;
  /** A few words after the heading. */
  note?: ReactNode;
  /** At the end of the heading's line. */
  aside?: ReactNode;
  /** Under a line at the bottom of the card: a note, and one button at most. */
  foot?: ReactNode;
  /** For rows, which reach from edge to edge and bring their own room. */
  isFlush?: boolean;
  children: ReactNode;
}

/** A white card with a heading, and a line under it. */
export function Section({
  title,
  headingId,
  note,
  aside,
  foot,
  isFlush = false,
  children,
}: SectionProps) {
  const ownId = useId();
  const id = headingId ?? ownId;
  const isFramed = isFlush || foot !== undefined;
  return (
    <section className={isFramed ? "card framed" : "card"} aria-labelledby={id}>
      <header className="card-head">
        <h2 id={id} tabIndex={headingId ? -1 : undefined}>
          {title}
        </h2>
        {note && <span className="card-note">{note}</span>}
        {aside}
      </header>
      {isFramed && !isFlush ? <div className="card-body">{children}</div> : children}
      {foot && <footer className="card-foot">{foot}</footer>}
    </section>
  );
}

/** One part of a card that has its own heading already. A line divides it from the part before. */
export function CardPart({
  title,
  headingId,
  children,
}: Pick<SectionProps, "title" | "headingId" | "children">) {
  const ownId = useId();
  const id = headingId ?? ownId;
  return (
    <section className="card-part" aria-labelledby={id}>
      <h3 id={id} tabIndex={headingId ? -1 : undefined}>
        {title}
      </h3>
      {children}
    </section>
  );
}
