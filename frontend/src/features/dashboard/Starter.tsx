import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { strings } from "../../strings/index.ts";

const { starter } = strings.dashboard;

/** What each part will show a new business, and the step that starts it. Never a sample chart. */
export function Starter() {
  const isOwner = useUser().role === "owner";
  return (
    <>
      <h2 className="dash-sentence">{starter.sentence}</h2>
      {starter.parts.map(({ title, text, start }) => (
        <section key={title} className="dash-section dash-starter">
          <div>
            <h2>{title}</h2>
            <p className="muted">{text}</p>
          </div>
          {start && (isOwner || !start.isOwners) && (
            <Link className="button quiet" href={start.href}>
              {start.action}
            </Link>
          )}
        </section>
      ))}
    </>
  );
}
