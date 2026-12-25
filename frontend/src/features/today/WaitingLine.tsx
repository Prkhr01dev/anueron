import type { ReactNode } from "react";
import { Link } from "../../app/router.tsx";
import { Icon } from "../../components/Icon.tsx";

interface WaitingLineProps {
  to: string;
  name: string;
  detail: string;
  status: ReactNode;
}

/** One thing a person should look at, and the link to it. */
export function WaitingLine({ to, name, detail, status }: WaitingLineProps) {
  return (
    <li>
      <Link className="item" href={to}>
        <span className="item-main">
          <strong>{name}</strong>
          <span className="muted small">{detail}</span>
        </span>
        {status}
        <Icon name="right" />
      </Link>
    </li>
  );
}
