import type { ReactNode } from "react";
import { Brand } from "../../components/Brand.tsx";
import { Page } from "../../components/Page.tsx";

interface EntryPageProps {
  title: string;
  intro: string;
  children: ReactNode;
}

/** The frame around the pages a signed-out person sees. */
export function EntryPage({ title, intro, children }: EntryPageProps) {
  return (
    <div className="entry">
      <Brand />
      <main>
        <Page title={title}>
          <div className="card">
            {children}
            <p className="muted small">{intro}</p>
          </div>
        </Page>
      </main>
    </div>
  );
}
