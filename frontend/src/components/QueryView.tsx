import type { ReactNode } from "react";
import { isMissing } from "../api/errors.ts";
import { Link } from "../app/router.tsx";
import { strings } from "../strings/index.ts";
import { Bones } from "./Bones.tsx";
import { Button } from "./Button.tsx";
import { EmptyState } from "./EmptyState.tsx";
import { ErrorNotice } from "./Notice.tsx";

/** What to say when a record is not here, and the list to go on from. */
export interface Missing {
  /** What kind of record, such as "Order". */
  name: string;
  list: { href: string; label: string };
}

interface QueryViewProps<Data> {
  query: {
    data: Data | undefined;
    error: Error | null;
    isFetching: boolean;
    refetch: () => unknown;
  };
  /** For a record with a page of its own. */
  missing?: Missing;
  /** Its shape while it loads. By default a few grey lines. */
  loading?: ReactNode;
  children: (data: Data) => ReactNode;
}

/** Loading, error and success for one query. Data already shown stays when a refresh fails. */
export function QueryView<Data>({ query, missing, loading, children }: QueryViewProps<Data>) {
  const { data, error, isFetching, refetch } = query;
  // Asking for it again would give the same answer.
  if (data === undefined && isMissing(error)) {
    return missing ? (
      <EmptyState
        icon="search"
        title={strings.errors.missing(missing.name)}
        text={strings.errors.mayBeDeleted}
      >
        <Link className="button" href={missing.list.href}>
          {strings.errors.toList(missing.list.label)}
        </Link>
      </EmptyState>
    ) : (
      <EmptyState icon="search" text={strings.errors.notHere} />
    );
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
