import { useEffect, useState, type ReactNode } from "react";
import { Icon, type IconName } from "../../../components/Icon.tsx";
import { formatDayTime, formatTime, todayInIndia } from "../../../format.ts";
import { useCardPlace } from "./place.ts";

interface CardFrameProps {
  icon: IconName;
  title: string;
  /** Its state, when it has one. */
  status?: ReactNode;
  /** What was done with it. The whole card is then this one line. */
  done?: ReactNode;
  /** Why there is nothing left to do in it, although nothing was done with it. */
  over?: string | undefined;
  children?: ReactNode;
}

/**
 * Something the assistant suggests. Only a person's click on a button in it does anything. The
 * content of a card that is only a line is not there, so it loads nothing.
 */
export function CardFrame({ icon, title, status, done, over, children }: CardFrameProps) {
  const { isLarge, at, onFinished } = useCardPlace();
  const [isOpen, setIsOpen] = useState<boolean | null>(null);
  const isFinished = Boolean(done ?? over);
  useEffect(() => onFinished(isFinished), [isFinished, onFinished]);

  if (done) {
    return (
      <p className="done-line">
        <Icon name="check" />
        <span>{done}</span>
        <time dateTime={at}>{shortTime(at)}</time>
      </p>
    );
  }
  if (over) {
    return (
      <p className="over-line">
        <Icon name={icon} />
        <span>
          {title}. <span className="faint">{over}</span>
        </span>
      </p>
    );
  }
  const shows = isOpen ?? isLarge;
  if (!shows) {
    return (
      <button
        type="button"
        className="tool-line"
        aria-expanded={false}
        onClick={() => setIsOpen(true)}
      >
        <Icon name={icon} />
        <span>{title}</span>
        <Icon name="down" look="small" />
      </button>
    );
  }
  return (
    <section className="tool" aria-label={title}>
      <header>
        <Icon name={icon} />
        <h3>{title}</h3>
        {status}
      </header>
      {children}
    </section>
  );
}

export function CardFoot({ note, children }: { note?: ReactNode; children?: ReactNode }) {
  return (
    <footer>
      <p>{note}</p>
      {children}
    </footer>
  );
}

function shortTime(iso: string): string {
  return todayInIndia(new Date(iso)) === todayInIndia() ? formatTime(iso) : formatDayTime(iso);
}
