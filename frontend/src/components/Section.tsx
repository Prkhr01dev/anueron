import { useId, type ReactNode } from "react";

interface SectionProps {
  title: string;
  /** For a heading that `moveFocus` goes to. */
  headingId?: string;
  children: ReactNode;
}

/** A white card with a heading. */
export function Section({ title, headingId, children }: SectionProps) {
  const ownId = useId();
  const id = headingId ?? ownId;
  return (
    <section className="card" aria-labelledby={id}>
      <h2 id={id} tabIndex={headingId ? -1 : undefined}>
        {title}
      </h2>
      {children}
    </section>
  );
}
