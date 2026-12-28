import type { UseQueryResult } from "@tanstack/react-query";
import type { ComponentProps, ReactNode } from "react";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";

const { common, dashboard } = strings;

/** Of the twelve columns of the page. Below 1080 px each panel has a row of its own. */
type Columns = 5 | 6 | 7 | 12;

/** Its place on the page. What stands beside it in the row is as high. */
export function Place({ columns, children }: { columns: Columns; children: ReactNode }) {
  return <div className={`place columns-${columns}`}>{children}</div>;
}

type Query<Data> = Pick<
  UseQueryResult<Data>,
  "data" | "error" | "isFetching" | "isPlaceholderData"
> & { refetch: () => unknown };

interface PanelProps<Data> extends Pick<
  ComponentProps<typeof Section>,
  "title" | "note" | "aside" | "foot" | "isFlush"
> {
  query: Query<Data>;
  /** Its shape while it loads. */
  loading?: ReactNode;
  children: (data: Data) => ReactNode;
}

/** One request in a card. Another one that is slow or fails changes nothing here. */
export function Panel<Data>({
  query,
  loading,
  children,
  isFlush = true,
  ...card
}: PanelProps<Data>) {
  return (
    <Section {...card} isFlush={isFlush}>
      <Part name={card.title} query={query} loading={loading}>
        {children}
      </Part>
    </Section>
  );
}

interface PartProps<Data> {
  /** Names it when it cannot be loaded. */
  name: string;
  query: Query<Data>;
  loading?: ReactNode;
  children: (data: Data) => ReactNode;
}

/** Old numbers stay when a refresh fails, and are dimmed while others load. */
export function Part<Data>({ name, query, loading, children }: PartProps<Data>) {
  const { data, error, isFetching, isPlaceholderData, refetch } = query;
  return (
    <>
      {error && (
        <div className="part-failed" role="alert">
          <Icon name="warning" />
          <div>
            <p>
              <strong>{data === undefined ? dashboard.failed(name) : dashboard.stale}</strong>{" "}
              {dashboard.failedNote}
            </p>
            <ErrorNotice error={error} />
          </div>
          <Button isBusy={isFetching} onClick={() => void refetch()}>
            {common.tryAgain}
          </Button>
        </div>
      )}
      {data !== undefined ? (
        <div className="part" aria-busy={isPlaceholderData}>
          {children(data)}
        </div>
      ) : (
        !error && (loading ?? <PanelBones />)
      )}
    </>
  );
}

/** For a panel without rows. */
export function PanelBones({ lines = 5 }: { lines?: number }) {
  return (
    <div className="card-body">
      <Bones lines={lines} />
    </div>
  );
}

/** One line for a panel that has nothing, so that its place is not empty. */
export function Nothing({ children }: { children: ReactNode }) {
  return <p className="card-body muted">{children}</p>;
}
