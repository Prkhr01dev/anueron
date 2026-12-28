import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { urlOf, type Schemas } from "../../api/client.ts";
import { isMissing } from "../../api/errors.ts";
import { announce } from "../../app/announce.ts";
import { Link, useSearchParam } from "../../app/router.tsx";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { ErrorNotice, Notice } from "../../components/Notice.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { formatDate } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { DemoCall } from "./DemoCall.tsx";
import { DemoView, WholePage } from "./DemoView.tsx";
import { isBusy, needsLink } from "./problem.ts";
import { demoCallQuery, demoCallsQuery } from "./queries.ts";
import { summaryOf } from "./words.ts";

const { demo } = strings;

/** The calls beside the one that is open. The address says which one, or it is the newest. */
export function SharedCalls() {
  const [chosen] = useSearchParam("call");
  const list = useInfiniteQuery(demoCallsQuery);
  const calls = list.data?.pages.flatMap((page) => page.items);
  const id = chosen || calls?.[0]?.id;
  const call = useQuery({ ...demoCallQuery(id ?? ""), enabled: Boolean(id) });
  const isTakenBack = isMissing(call.error);
  useNews(id, isTakenBack ? demo.notShared.title : call.data && summaryOf(call.data));

  /** The button goes away with the last calls. Then Tab leads on from the call above it. */
  async function showOlder(button: HTMLElement): Promise<void> {
    const above = button.closest("li")?.previousElementSibling?.querySelector("a");
    const { hasNextPage } = await list.fetchNextPage();
    const { activeElement, body } = document;
    const isLost = activeElement === button || activeElement === body;
    if (!hasNextPage && isLost) above?.focus({ preventScroll: true });
  }

  // The link can end while somebody looks around. Then nothing stays on the screen.
  if (needsLink(call.error)) return <WholePage icon="lock" {...demo.private} />;
  return (
    <DemoView
      // A page of older calls that failed says so under the list, which stays.
      query={{ ...list, data: calls, error: calls && !needsLink(list.error) ? null : list.error }}
      loading={
        <div className="demo-body">
          <div className="demo-calls">
            <Bones lines={3} />
          </div>
          <Bones lines={6} />
        </div>
      }
    >
      {(shared) =>
        shared.length === 0 ? (
          <WholePage icon="calls" {...demo.empty} />
        ) : (
          <div className="demo-body">
            <nav className="demo-calls" aria-label={demo.calls}>
              <ul>
                {shared.map((each) => (
                  <li key={each.id}>
                    <CallLink call={each} isOpen={each.id === id} />
                  </li>
                ))}
                {list.hasNextPage && (
                  <li>
                    <Button
                      isBusy={list.isFetchingNextPage}
                      onClick={({ currentTarget }) => void showOlder(currentTarget)}
                    >
                      {demo.older}
                    </Button>
                  </li>
                )}
              </ul>
              {isBusy(list.error) ? (
                <Notice tone="attention">{demo.busy}</Notice>
              ) : (
                <ErrorNotice error={list.error} />
              )}
            </nav>
            <div>
              {isTakenBack ? (
                <EmptyState icon="search" {...demo.notShared} />
              ) : (
                <DemoView query={call} loading={<Bones lines={6} />}>
                  {(detail) => <DemoCall key={detail.id} call={detail} />}
                </DemoView>
              )}
            </div>
          </div>
        )
      }
    </DemoView>
  );
}

function CallLink({ call, isOpen }: { call: Schemas["DemoCall"]; isOpen: boolean }) {
  return (
    <Link
      href={urlOf("/demo", { query: { call: call.id } })}
      aria-current={isOpen ? "true" : undefined}
    >
      <strong>
        <PlainText text={call.playbook} />
      </strong>
      <span className="muted small">
        {demo.heading(formatDate(call.day), strings.calls.outcomes[call.outcome])}
      </span>
    </Link>
  );
}

/** Reads out what is there after another call was chosen. The focus stays on its link. */
function useNews(id: string | undefined, words: string | undefined): void {
  const last = useRef<string>(undefined);
  useEffect(() => {
    if (!id || !words) return;
    if (last.current && last.current !== id) announce(words);
    last.current = id;
  }, [id, words]);
}
