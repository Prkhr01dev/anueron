import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { FigureBones } from "../../components/FigureStrip.tsx";
import { Page } from "../../components/Page.tsx";
import { strings } from "../../strings/index.ts";
import { Part, Place } from "./Block.tsx";
import { CanITrustIt } from "./CanITrustIt.tsx";
import { FourFigures } from "./FourFigures.tsx";
import { Headline } from "./Headline.tsx";
import { CallsEachDay, CallToOrder } from "./HowItWent.tsx";
import { LatestCalls } from "./LatestCalls.tsx";
import { NeedsYou } from "./NeedsYou.tsx";
import { callFiguresQuery, callsQuery, peopleQuery, requestsQuery, type Scope } from "./queries.ts";
import { ScopeFilters, useScope } from "./ScopeFilters.tsx";
import { Starter } from "./Starter.tsx";
import { hasEverCalledQuery } from "./starting.ts";
import { ThatDay } from "./ThatDay.tsx";
import { WhatTheyAnswered, WhatTheyWant } from "./WhatTheyWant.tsx";
import { WhenTheyCall } from "./WhenTheyCall.tsx";
import { WhoToTalkTo } from "./WhoToTalkTo.tsx";

/** A sentence, four figures and the owner's questions. Each part loads by itself. */
export function DashboardPage() {
  const { scope, preset } = useScope();
  const ever = useQuery(hasEverCalledQuery);
  return (
    <Page
      isFullWidth
      title={strings.dashboard.title}
      aside={<ScopeFilters scope={scope} preset={preset} />}
    >
      <div className="dash">
        {ever.isPending && <FigureBones />}
        {ever.data === false && <Starter />}
        {(ever.data ?? ever.isError) && <TheDays scope={scope} />}
        <Link className="text-link small" href="/accuracy">
          {strings.accuracy.link}
        </Link>
      </div>
    </Page>
  );
}

function TheDays({ scope }: { scope: Scope }) {
  const figures = useQuery(callFiguresQuery(scope));
  return (
    <>
      <Part name={strings.dashboard.went.title} query={figures} loading={<FigureBones />}>
        {(known) => <Headline figures={known} scope={scope} />}
      </Part>
      {figures.data === undefined || figures.data.path.calls === 0 ? (
        <WithoutCalls scope={scope} />
      ) : (
        <Panels figures={figures.data} scope={scope} isOld={figures.isPlaceholderData} />
      )}
    </>
  );
}

/** What is true whatever these days had. Also while the figures load or have failed. */
function WithoutCalls({ scope }: { scope: Scope }) {
  const { data: people } = useQuery(peopleQuery(scope));
  const hasQuiet = people !== undefined && people.quiet.count > 0;
  return (
    <div className="panels">
      <Place columns={hasQuiet ? 6 : 12}>
        <NeedsYou />
      </Place>
      {hasQuiet && (
        <Place columns={6}>
          <WhoToTalkTo scope={scope} calls={undefined} />
        </Place>
      )}
    </div>
  );
}

interface PanelsProps {
  figures: Schemas["CallFigures"];
  scope: Scope;
  /** Of the choice before, while the new figures load. */
  isOld: boolean;
}

/** The same frame with one call and with hundreds. */
function Panels({ figures, scope, isOld }: PanelsProps) {
  const calls = useQuery(callsQuery(scope));
  const asked = useQuery(requestsQuery(scope));
  const isComplete = !asked.isError && !asked.data?.next_before;
  const isOneDay = scope.days.first === scope.days.last;
  // The grid of the hours needs the whole width, and then the days beside it do too.
  const hasGrid = figures.incoming.hours.length > 0;
  return (
    <>
      <div className="part" aria-busy={isOld}>
        <FourFigures
          figures={figures}
          calls={calls.data?.items}
          requests={isComplete ? asked.data?.items : null}
          scope={scope}
        />
      </div>
      <div className="panels">
        <Place columns={7}>
          <NeedsYou />
        </Place>
        <Place columns={5}>
          <CallToOrder figures={figures} scope={scope} />
        </Place>
        {isOneDay && (
          <Place columns={12}>
            <ThatDay scope={scope} />
          </Place>
        )}
        <Place columns={hasGrid ? 12 : 7}>
          <CallsEachDay figures={figures} scope={scope} />
        </Place>
        <Place columns={hasGrid ? 12 : 5}>
          <WhenTheyCall figures={figures} scope={scope} />
        </Place>
        <Place columns={6}>
          <WhatTheyWant scope={scope} />
        </Place>
        <Place columns={6}>
          <WhoToTalkTo scope={scope} calls={calls.data?.items} />
        </Place>
        <WhatTheyAnswered scope={scope} />
        <Place columns={7}>
          <LatestCalls query={calls} count={figures.path.calls} scope={scope} />
        </Place>
        <Place columns={5}>
          <CanITrustIt scope={scope} />
        </Place>
      </div>
    </>
  );
}
