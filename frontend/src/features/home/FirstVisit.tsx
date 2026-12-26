import type { ReactNode } from "react";
import { Icon } from "../../components/Icon.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { strings } from "../../strings/index.ts";

const { first } = strings.home;

interface FirstVisitProps {
  composer: ReactNode;
  guide: ReactNode;
  /** Puts a text into the message box, to be changed there. */
  onUse: (text: string) => void;
}

/** A business in which nothing is set up yet: one question, and what comes of the answer. */
export function FirstVisit({ composer, guide, onUse }: FirstVisitProps) {
  const { sample } = first;
  return (
    <div className="first-visit">
      <div>
        <h2>{first.title}</h2>
        <p>{first.text}</p>
        {composer}
        <h3 className="visually-hidden">{first.starts}</h3>
        <ul className="starts">
          {first.examples.map(({ name, text }) => (
            <li key={name}>
              <button type="button" onClick={() => onUse(text)}>
                <span className="small">{name}</span>
                <span className="start-text">{text}</span>
                <Icon name="right" look="small" />
              </button>
            </li>
          ))}
        </ul>
      </div>
      <aside>
        {guide}
        <section>
          <h2>{first.back}</h2>
          <figure className="sample">
            <figcaption>{sample.label}</figcaption>
            <p>{sample.who}</p>
            <blockquote>
              <PlainText text={sample.words} />
            </blockquote>
            <strong>{sample.value}</strong>
          </figure>
          <p className="muted small">{sample.note}</p>
        </section>
      </aside>
    </div>
  );
}
