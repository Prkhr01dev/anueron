import type { ReactNode } from "react";
import { Link } from "../app/router.tsx";
import { strings } from "../strings/index.ts";

export interface Figure {
  label: string;
  /** 0 is written as "None", and has no picture. */
  value: string | number;
  note?: string | undefined;
  href?: string | undefined;
  /** Repeats the value, so it is hidden from screen readers. */
  picture?: ReactNode;
}

/** Two to four figures in one outlined strip. */
export function FigureStrip({ label, figures }: { label: string; figures: readonly Figure[] }) {
  return (
    <ul className="figures" aria-label={label}>
      {figures.map((figure) => (
        <li key={figure.label}>
          {figure.href ? (
            <Link className="figure-cell" href={figure.href}>
              <Cell {...figure} />
            </Link>
          ) : (
            <span className="figure-cell">
              <Cell {...figure} />
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}

function Cell({ label, value, note, picture }: Figure) {
  return (
    <>
      <span className="figure-label">{label}</span>{" "}
      <strong className="figure-value">{value === 0 ? strings.common.none : value}</strong>{" "}
      {note && <span className="figure-note">{note}</span>}
      {value !== 0 && picture && <span className="figure-picture">{picture}</span>}
    </>
  );
}

export function FigureBones({ cells = 4 }: { cells?: number }) {
  return (
    <div className="figures figure-bones" role="status">
      <span className="visually-hidden">{strings.common.loading}</span>
      {Array.from({ length: cells }, (_, index) => (
        <span key={index} className="figure-cell">
          <i />
          <i />
          <i />
        </span>
      ))}
    </div>
  );
}
