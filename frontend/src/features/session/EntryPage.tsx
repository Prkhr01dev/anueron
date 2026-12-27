import type { ReactNode } from "react";
import { Brand } from "../../components/Brand.tsx";
import { Page } from "../../components/Page.tsx";

interface EntryPageProps {
  title: string;
  /** What this page is for, read before the form. */
  intro?: string;
  /** Another way on, under the form. */
  note?: ReactNode;
  children: ReactNode;
}

/** The frame around the pages a signed-out person sees: one calm column. */
export function EntryPage({ title, intro, note, children }: EntryPageProps) {
  return (
    <div className="entry">
      <main>
        <Brand />
        <Page title={title}>
          {intro && <p className="muted">{intro}</p>}
          {children}
          {note && <p className="muted small">{note}</p>}
        </Page>
      </main>
    </div>
  );
}
