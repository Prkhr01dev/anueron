import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ANNOUNCER } from "../../app/announce.ts";
import { Bones } from "../../components/Bones.tsx";
import { Brand } from "../../components/Brand.tsx";
import { strings } from "../../strings/index.ts";
import { useLinkToken, type LinkToken } from "../session/linkToken.ts";
import { DemoView } from "./DemoView.tsx";
import { visitQuery } from "./queries.ts";
import { SharedCalls } from "./SharedCalls.tsx";

const { demo, shell } = strings;

/**
 * Finished calls for people with the private link, without a login. It asks for no session, and
 * offers no way to sign up.
 */
export function DemoPage({ link }: { link: LinkToken | null }) {
  const key = useLinkToken(link);
  return (
    <>
      <title>{demo.tab}</title>
      <a className="skip" href="#main">
        {shell.skip}
      </a>
      <p {...ANNOUNCER} />
      <header className="demo-bar">
        <Brand href={demo.landing} />
      </header>
      <main id="main" className="demo" tabIndex={-1}>
        <div className="demo-intro">
          <h1 className="sentence">{demo.title}</h1>
          <p className="page-intro">{demo.intro}</p>
          <p className="small">
            <strong>{shell.simulated}.</strong> <span className="muted">{demo.whoPlayed}</span>
          </p>
        </div>
        {/* Without a key, the cookie of an earlier visit may still open it. */}
        {key ? <Visit key={key} linkKey={key} /> : <SharedCalls />}
      </main>
    </>
  );
}

let visits = 0;

/** The calls are asked for only once the server knows the link. */
function Visit({ linkKey }: { linkKey: string }) {
  const [visit] = useState(() => ++visits);
  const query = useQuery(visitQuery(visit, linkKey));
  return (
    <DemoView query={query} loading={<Bones />}>
      {() => <SharedCalls />}
    </DemoView>
  );
}
