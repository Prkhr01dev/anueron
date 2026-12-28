import type { Schemas } from "../../api/client.ts";
import type { PartOfWhole } from "../../components/charts/parts.ts";
import { Pips } from "../../components/charts/Pips.tsx";
import { TalkWave } from "../../components/charts/TalkWave.tsx";
import { FigureStrip } from "../../components/FigureStrip.tsx";
import { formatDuration } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { newestFirst, type Requests } from "../calls/became.ts";
import { OUTCOMES } from "./figures.ts";
import { listOf, type Scope } from "./queries.ts";

const { strip } = strings.dashboard;

interface FourFiguresProps {
  figures: Schemas["CallFigures"];
  /** The newest of the calls that are counted, for their lengths. */
  calls: readonly Schemas["CallSummary"][] | undefined;
  /** The requests from these calls, if all of them are known. */
  requests: Requests;
  scope: Scope;
}

/** The four figures of the page. Each is the server's own, and opens what it counts. */
export function FourFigures({ figures, calls, requests, scope }: FourFiguresProps) {
  const { path, incoming, days, talk, waiting, orders } = figures;
  const outcomes = OUTCOMES.map((look) => ({
    look,
    count: days.reduce((sum, day) => sum + day[look], 0),
  }));
  // The lists are read a moment apart from the figures, so they may not agree for a while.
  const all = requests && requests.length >= waiting + orders ? requests : null;
  const declined = all?.filter(({ status }) => status === "declined").length ?? 0;
  const amongAll = (part: PartOfWhole) =>
    all && <Pips parts={[part, { look: "rest", count: all.length - part.count }]} />;
  return (
    <FigureStrip
      label={strip.title}
      figures={[
        {
          label: strip.calls,
          value: path.calls,
          note: strip.ways(incoming.calls, path.calls - incoming.calls),
          href: listOf("/calls", scope, { outcome: "attempted" }),
          picture: <Pips parts={outcomes} />,
        },
        {
          label: strip.talk,
          value: talk.calls === 0 ? 0 : strip.minutes(talk.minutes),
          note:
            talk.median_seconds === null
              ? undefined
              : strip.usual(formatDuration(talk.median_seconds * 1000)),
          href: listOf("/calls", scope, { recorded: "yes" }),
          picture: (
            <TalkWave
              lengths={newestFirst(calls ?? [])
                .flatMap(({ recording_ms }) => recording_ms ?? [])
                .reverse()}
            />
          ),
        },
        {
          label: strip.waiting,
          value: waiting,
          note: waiting === 0 ? strip.allDecided : all ? strip.ofRequests(all.length) : undefined,
          href: listOf("/approvals", scope),
          picture: amongAll({ look: "pressing", count: waiting }),
        },
        {
          label: strip.orders,
          value: orders,
          note: declined > 0 ? strip.declined(declined) : undefined,
          href: listOf("/orders", scope),
          picture: amongAll({ look: "approved", count: orders }),
        },
      ]}
    />
  );
}
