import { useQuery } from "@tanstack/react-query";
import { Bones } from "../../components/Bones.tsx";
import { Page } from "../../components/Page.tsx";
import { strings } from "../../strings/index.ts";
import { CanITrustIt } from "./CanITrustIt.tsx";
import { FEWEST_FOR_CHARTS } from "./callRows.ts";
import { HowItWent } from "./HowItWent.tsx";
import { NeedsYou } from "./NeedsYou.tsx";
import { callFiguresQuery } from "./queries.ts";
import { ScopeFilters, useScope } from "./ScopeFilters.tsx";
import { Starter } from "./Starter.tsx";
import { hasEverCalledQuery } from "./starting.ts";
import { ThatDay } from "./ThatDay.tsx";
import { TheCalls } from "./TheCalls.tsx";
import { WhatTheyWant } from "./WhatTheyWant.tsx";
import { WhenTheyCall } from "./WhenTheyCall.tsx";
import { WhoToTalkTo } from "./WhoToTalkTo.tsx";

/** The owner's questions in the order they are asked. Each part loads by itself. */
export function DashboardPage() {
  const { scope, preset } = useScope();
  const calls = useQuery(callFiguresQuery(scope));
  const ever = useQuery(hasEverCalledQuery);
  const { path, previous, talk } = calls.data ?? {};
  // Under a few calls, what holds nothing is not drawn. Unknown counts are treated as many.
  const isShort = path !== undefined && path.calls < FEWEST_FOR_CHARTS;
  const hasBefore = previous !== undefined && previous.path.calls > 0;
  const isOneDay = scope.days.first === scope.days.last;
  return (
    <Page
      isFullWidth
      title={strings.dashboard.title}
      aside={<ScopeFilters scope={scope} preset={preset} />}
    >
      <NeedsYou />
      <div className="dash">
        {ever.isPending && <Bones lines={9} />}
        {ever.data === false && <Starter />}
        {(ever.data ?? ever.isError) && (
          <>
            <HowItWent query={calls} scope={scope} />
            {isShort && path.calls > 0 && talk && <TheCalls scope={scope} talk={talk} />}
            {isOneDay && <ThatDay scope={scope} />}
            {!isShort && <WhenTheyCall query={calls} scope={scope} />}
            <WhatTheyWant scope={scope} hasBefore={hasBefore} isOptional={isShort} />
            <WhoToTalkTo scope={scope} hasBefore={hasBefore} isOptional={isShort} />
            <CanITrustIt scope={scope} isOptional={isShort} />
          </>
        )}
      </div>
    </Page>
  );
}
