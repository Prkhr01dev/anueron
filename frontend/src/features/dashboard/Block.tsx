import type { UseQueryResult } from "@tanstack/react-query";
import { useId, type ReactNode } from "react";
import { Bones } from "../../components/Bones.tsx";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";
import type { Scope } from "./queries.ts";

const { common, dashboard } = strings;

/** A section that asks for its own figures. */
export interface SectionProps {
  scope: Scope;
  /** Without calls in the period before, nothing is compared with it. */
  hasBefore: boolean;
  /** Drawn only once it is known to hold something. */
  isOptional: boolean;
}

/** One question of the owner, with the parts that answer it. */
export function Question({ title, children }: { title: string; children: ReactNode }) {
  const id = useId();
  return (
    <section className="dash-section" aria-labelledby={id}>
      <h2 id={id}>{title}</h2>
      {children}
    </section>
  );
}

interface PartProps<Data> {
  /** Names it when it cannot be loaded. */
  name: string;
  query: UseQueryResult<Data>;
  /** How many grey lines stand in while it loads. */
  lines?: number;
  children: (data: Data) => ReactNode;
}

/** One request. Another one that is slow or fails changes nothing here. */
export function Part<Data>({ name, query, lines = 4, children }: PartProps<Data>) {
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
        !error && <Bones lines={lines} />
      )}
    </>
  );
}
