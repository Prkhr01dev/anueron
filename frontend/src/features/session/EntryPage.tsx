import type { ReactNode } from "react";
import { Brand } from "../../components/Brand.tsx";
import { Icon } from "../../components/Icon.tsx";
import { Page } from "../../components/Page.tsx";
import { strings } from "../../strings/index.ts";

const { promise } = strings.session;

interface EntryPageProps {
  title: string;
  /** What this page is for, read before the form. */
  intro?: string;
  /** Another way on, under the form. */
  note?: ReactNode;
  children: ReactNode;
}

/** The frame around the pages a signed-out person sees. Beside the form: what Anueron does. */
export function EntryPage({ title, intro, note, children }: EntryPageProps) {
  return (
    <div className="grid min-h-dvh lg:grid-cols-2">
      <main className="entry flex min-w-0 flex-col px-(--pad) py-6 sm:px-10 sm:py-8">
        <Brand />
        <div className="mx-auto grid w-full max-w-[25rem] flex-1 content-center py-10">
          <Page title={title}>
            {intro && <p className="-mt-2 text-muted-foreground">{intro}</p>}
            {children}
            {note && <div className="text-[0.8125rem] text-muted-foreground">{note}</div>}
          </Page>
        </div>
      </main>
      <WhatItDoes />
    </div>
  );
}

/** The first words of every call, and what becomes of it. */
function WhatItDoes() {
  return (
    <aside className="m-3 grid content-center rounded-2xl bg-info px-12 py-10 max-lg:hidden">
      <div className="mx-auto grid w-full max-w-md gap-9">
        <figure className="grid gap-3">
          <figcaption className="text-[0.8125rem] font-medium text-info-foreground">
            {promise.label}
          </figcaption>
          <blockquote
            lang="hi"
            className="rounded-2xl rounded-bl-md bg-night px-6 py-5 text-xl leading-relaxed text-white"
          >
            {promise.words}
          </blockquote>
        </figure>
        <ol className="grid gap-5">
          {promise.steps.map(({ icon, title, text }) => (
            <li key={title} className="flex gap-4">
              <span className="inline-flex size-10 shrink-0 items-center justify-center rounded-lg bg-background text-info-foreground">
                <Icon name={icon} />
              </span>
              <div>
                <h2 className="font-sans text-base font-semibold tracking-normal">{title}</h2>
                <p className="text-muted-foreground">{text}</p>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </aside>
  );
}
