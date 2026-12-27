import type { ComponentProps } from "react";
import { Page } from "./Page.tsx";
import { QueryView, type Missing } from "./QueryView.tsx";

interface RecordPageProps<Data> extends Pick<
  ComponentProps<typeof QueryView<Data>>,
  "query" | "children"
> {
  /** Also the title while there is no record to take one from. */
  missing: Missing;
}

/** A record whose view brings its own `Page`. Without a record it still has a title and a way back. */
export function RecordPage<Data>({ query, missing, children }: RecordPageProps<Data>) {
  if (query.data !== undefined || !query.error) {
    return <QueryView query={query}>{children}</QueryView>;
  }
  return (
    <Page title={missing.name} back={missing.list}>
      <QueryView query={query} missing={missing}>
        {children}
      </QueryView>
    </Page>
  );
}
