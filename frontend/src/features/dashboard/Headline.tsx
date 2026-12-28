import type { Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { formatDays, lengthOf, type Days } from "../../components/period.ts";
import { dayAfter } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { linked } from "./figures.ts";
import { listOf, type Scope } from "./queries.ts";

const { went } = strings.dashboard;

interface HeadlineProps {
  figures: Schemas["CallFigures"];
  scope: Scope;
}

/** What the days say, in one sentence, before any picture. */
export function Headline({ figures, scope }: HeadlineProps) {
  const { path, previous } = figures;
  if (path.calls === 0) {
    return (
      <h2 className="dash-sentence">
        {went.none(lengthOf(scope.days))} <span className="muted">{went.noneNext}</span>
      </h2>
    );
  }
  return (
    <header>
      <Sentence figures={figures} scope={scope} />
      {previous.path.calls > 0 && (
        <p className="muted">
          {went.compared(
            path.calls,
            { ...previous.path, orders: previous.orders },
            formatDays(daysBefore(scope.days)),
          )}
        </p>
      )}
    </header>
  );
}

function daysBefore({ first, last }: Days): Days {
  return { first: dayAfter(first, -lengthOf({ first, last })), last: dayAfter(first, -1) };
}

/** The server's own sentence. Each of its figures opens the records it counts. */
function Sentence({ figures: { headline, path, orders, waiting }, scope }: HeadlineProps) {
  const parts = linked(headline, [
    {
      text: went.figures.calls(path.calls),
      href: listOf("/calls", scope, { outcome: "attempted" }),
    },
    {
      text: went.figures.completed(path.completed),
      href: listOf("/calls", scope, { outcome: "completed" }),
    },
    { text: went.figures.orders(orders), href: listOf("/orders", scope) },
    { text: went.figures.waiting(waiting), href: listOf("/approvals", scope) },
  ]);
  return (
    <h2 className="dash-sentence">
      {parts.map((part) =>
        typeof part === "string" ? (
          part
        ) : (
          <Link key={part.text} href={part.href}>
            {part.text}
          </Link>
        ),
      )}
    </h2>
  );
}
