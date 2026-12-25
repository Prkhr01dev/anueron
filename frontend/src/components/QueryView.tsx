import type { UseQueryResult } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { strings } from "../strings/index.ts";
import { Button } from "./Button.tsx";
import { ErrorNotice } from "./Notice.tsx";

interface QueryViewProps<Data> {
  query: Pick<UseQueryResult<Data>, "data" | "error" | "isFetching" | "refetch">;
  children: (data: Data) => ReactNode;
}

/** Loading, error and success for one query. Data already shown stays when a refresh fails. */
export function QueryView<Data>({ query, children }: QueryViewProps<Data>) {
  const { data, error, isFetching, refetch } = query;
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
      {data === undefined
        ? !error && (
            <p className="loading" role="status">
              {strings.common.loading}
            </p>
          )
        : children(data)}
    </>
  );
}
