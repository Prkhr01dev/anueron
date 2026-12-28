import type { ReactNode } from "react";
import { Link } from "../app/router.tsx";
import { strings } from "../strings/index.ts";
import { PlainText } from "./PlainText.tsx";

interface RowProps {
  /** An avatar, a product's mark or an icon. */
  mark: ReactNode;
  title: string;
  /** For a title that takes the focus once something in the row was saved. */
  titleId?: string;
  sub?: ReactNode;
  /** A status and a time, or one small button. */
  end?: ReactNode;
  /** What the row opens. A button in `end` stays above it. */
  href?: string;
}

/** One person, product or request in a card. It stands in a `RowList`. */
export function Row({ mark, title, titleId, sub, end, href }: RowProps) {
  return (
    <li className="entry">
      {mark}
      <span className="entry-main">
        {href ? (
          <Link id={titleId} className="entry-title opens" href={href}>
            <PlainText text={title} />
          </Link>
        ) : (
          <strong id={titleId} className="entry-title" tabIndex={titleId ? -1 : undefined}>
            <PlainText text={title} />
          </strong>
        )}
        {sub && <span className="entry-sub">{sub}</span>}
      </span>
      {end && <span className="entry-end">{end}</span>}
    </li>
  );
}

export function RowList({ label, children }: { label?: string; children: ReactNode }) {
  return (
    <ul className="entries" aria-label={label}>
      {children}
    </ul>
  );
}

/** As high as the rows that come. */
export function RowBones({ rows = 4 }: { rows?: number }) {
  return (
    <div className="entry-bones" role="status">
      <span className="visually-hidden">{strings.common.loading}</span>
      {Array.from({ length: rows }, (_, index) => (
        <span key={index} className="entry">
          <i className="round" />
          <span className="entry-main">
            <i />
            <i />
          </span>
        </span>
      ))}
    </div>
  );
}
