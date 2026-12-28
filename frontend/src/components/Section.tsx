import { useId, type ReactNode } from "react";

interface SectionProps {
  title: string;
  /** For a heading that `moveFocus` goes to. */
  headingId?: string;
  /** Beside the heading. */
  aside?: ReactNode;
  children: ReactNode;
}

/** A white card with a heading, and a line under it. */
export function Section({ title, headingId, aside, children }: SectionProps) {
  const ownId = useId();
  const id = headingId ?? ownId;
  return (
    <section className="card" aria-labelledby={id}>
      <header className="card-head">
        <h2 id={id} tabIndex={headingId ? -1 : undefined}>
          {title}
        </h2>
        {aside}
      </header>
      {children}
    </section>
  );
}

/** One part of a card that has its own heading already. A line divides it from the part before. */
export function CardPart({ title, headingId, children }: Omit<SectionProps, "aside">) {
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
