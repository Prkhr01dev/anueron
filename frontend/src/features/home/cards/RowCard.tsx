import type { ReactNode } from "react";
import { Icon, type IconName } from "../../../components/Icon.tsx";

interface RowCardProps {
  icon: IconName;
  title: string;
  note?: string | undefined;
  /** Its one link or button. */
  children: ReactNode;
  /** An error, for example. */
  below?: ReactNode;
}

/** A suggestion that only leads somewhere. */
export function RowCard({ icon, title, note, children, below }: RowCardProps) {
  return (
    <section className="tool tool-row" aria-label={title}>
      <Icon name={icon} />
      <div>
        <h3>{title}</h3>
        {note && <p className="muted small">{note}</p>}
      </div>
      {children}
      {below}
    </section>
  );
}
