import type { ReactNode } from "react";
import { Button } from "../../components/Button.tsx";
import { EmptyState, type EmptyStateProps } from "../../components/EmptyState.tsx";
import { Notice } from "../../components/Notice.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { strings } from "../../strings/index.ts";
import { isBusy, wholePage } from "./problem.ts";

const { demo } = strings;

interface DemoViewProps<Data> {
  query: {
    data: Data | undefined;
    error: Error | null;
    isFetching: boolean;
    refetch: () => unknown;
  };
  loading: ReactNode;
  children: (data: Data) => ReactNode;
}

/** `QueryView` with the answers that only the demo gives: no link, not open, too many requests. */
export function DemoView<Data>(props: DemoViewProps<Data>) {
  const { data, error, isFetching, refetch } = props.query;
  // What was loaded before goes too: it may have been taken back.
  const state = wholePage(error);
  if (state) return <WholePage {...state} />;
  if (data === undefined && isBusy(error)) {
    return <TooMany isBusy={isFetching} onRetry={() => void refetch()} />;
  }
  return <QueryView {...props} />;
}

export function TooMany({ isBusy, onRetry }: { isBusy: boolean; onRetry: () => void }) {
  return (
    <div className="stack">
      <Notice tone="attention">{demo.busy}</Notice>
      <Button isBusy={isBusy} onClick={onRetry}>
        {strings.common.tryAgain}
      </Button>
    </div>
  );
}

/** Instead of the calls, with the one way on. */
export function WholePage(state: Omit<EmptyStateProps, "children">) {
  return (
    <EmptyState {...state}>
      <a className="button" href={demo.landing}>
        {demo.about}
      </a>
    </EmptyState>
  );
}
