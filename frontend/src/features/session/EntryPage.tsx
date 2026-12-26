import type { ReactNode } from "react";
import { Brand } from "../../components/Brand.tsx";
import { Page } from "../../components/Page.tsx";

interface EntryPageProps {
  title: string;
  /** A note under the form. */
  intro: ReactNode;
  children: ReactNode;
}

/** The frame around the pages a signed-out person sees: one calm column. */
export function EntryPage({ title, intro, children }: EntryPageProps) {
  return (
    <div className="entry">
      <main>
        <Brand />
        <Page title={title}>
          {children}
          <p className="muted small">{intro}</p>
        </Page>
      </main>
    </div>
  );
}
