import type { ReactNode } from "react";
import { Link } from "../app/router.tsx";
import { formatTime } from "../format.ts";
import { Icon, type IconName } from "./Icon.tsx";
import { dayName, groupByDay } from "./period.ts";
import { PlainText } from "./PlainText.tsx";

export interface Moment {
  id: string;
  at: string;
  icon: IconName;
  /** A person has to do something about it. */
  needsAttention?: boolean;
  title: string;
  text?: ReactNode;
  tag?: ReactNode;
  href?: string;
}

/** What happened, by day, in the order it is given. */
export function Timeline({ label, moments }: { label: string; moments: readonly Moment[] }) {
  return (
    <ol className="timeline" aria-label={label}>
      {groupByDay(moments, ({ at }) => at).map(({ day, rows }) => (
        <li key={day}>
          <h3>{dayName(day)}</h3>
          <ol>
            {rows.map((moment) => (
              <Entry key={moment.id} {...moment} />
            ))}
          </ol>
        </li>
      ))}
    </ol>
  );
}

function Entry({ at, icon, needsAttention = false, title, text, tag, href }: Moment) {
  return (
    <li className="moment">
      <span className={needsAttention ? "moment-dot attention" : "moment-dot"}>
        <Icon name={icon} look="small" />
      </span>
      <span className="moment-main">
        {href ? (
          <Link className="entry-title opens" href={href}>
            <PlainText text={title} />
          </Link>
        ) : (
          <strong className="entry-title">
            <PlainText text={title} />
          </strong>
        )}{" "}
        {text && <span className="moment-text">{text}</span>}
      </span>
      <span className="moment-end">
        {tag}
        <time dateTime={at}>{formatTime(at)}</time>
      </span>
    </li>
  );
}
