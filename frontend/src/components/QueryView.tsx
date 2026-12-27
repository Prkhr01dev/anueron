import type { ReactNode } from "react";
import { isMissing } from "../api/errors.ts";
import { strings } from "../strings/index.ts";
import { Bones } from "./Bones.tsx";
import { Button } from "./Button.tsx";
import { EmptyState } from "./EmptyState.tsx";
import { ErrorNotice } from "./Notice.tsx";

interface QueryViewProps<Data> {
  query: {
    data: Data | undefined;
    error: Error | null;
    isFetching: boolean;
    refetch: () => unknown;
  };
  /** Its shape while it loads. By default a few grey lines. */
  loading?: ReactNode;
  children: (data: Data) => ReactNode;
}

/** Loading, error and success for one query. Data already shown stays when a refresh fails. */
export function QueryView<Data>({ query, loading, children }: QueryViewProps<Data>) {
  const { data, error, isFetching, refetch } = query;
  // Asking for it again would give the same answer.
  if (data === undefined && isMissing(error)) {
    return <EmptyState icon="search" text={strings.errors.notHere} />;
  }
  return (
    <>
      {error && (
        <div className="stack">
          <ErrorNotice error={error} />
          <Button isBusy={isFetching} onClick={() => void refetch()}>
            {strings.common.tryAgain}
          </Button>
        </div>
      )}
      {data === undefined ? !error && (loading ?? <Bones />) : children(data)}
    </>
  );
}
