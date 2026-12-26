import { useQuery } from "@tanstack/react-query";
import { Page } from "../../components/Page.tsx";
import { strings } from "../../strings/index.ts";
import { CanITrustIt } from "./CanITrustIt.tsx";
import { HowItWent } from "./HowItWent.tsx";
import { NeedsYou } from "./NeedsYou.tsx";
import { callFiguresQuery } from "./queries.ts";
import { ScopeFilters, useScope } from "./ScopeFilters.tsx";
import { Starter } from "./Starter.tsx";
import { hasEverCalledQuery } from "./starting.ts";
import { ThatDay } from "./ThatDay.tsx";
import { WhatTheyWant } from "./WhatTheyWant.tsx";
import { WhenTheyCall } from "./WhenTheyCall.tsx";
import { WhoToTalkTo } from "./WhoToTalkTo.tsx";

/** The owner's questions in the order they are asked. Each part loads by itself. */
export function DashboardPage() {
  const { scope, preset } = useScope();
  const calls = useQuery(callFiguresQuery(scope));
  const { data: hasEverCalled = true } = useQuery(hasEverCalledQuery);
  const isOneDay = scope.days.first === scope.days.last;
  return (
    <Page
      isFullWidth
      title={strings.dashboard.title}
      aside={<ScopeFilters scope={scope} preset={preset} />}
    >
      <NeedsYou />
      <div className="dash">
        {hasEverCalled ? (
          <>
            <HowItWent query={calls} scope={scope} />
            {isOneDay && <ThatDay scope={scope} />}
            <WhenTheyCall query={calls} scope={scope} />
            <WhatTheyWant scope={scope} />
            <WhoToTalkTo scope={scope} />
            <CanITrustIt scope={scope} />
          </>
        ) : (
          <Starter />
        )}
      </div>
    </Page>
  );
}
