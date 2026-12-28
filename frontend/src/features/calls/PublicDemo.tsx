import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, urlOf, type Schemas } from "../../api/client.ts";
import { isMissing } from "../../api/errors.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { OWNER } from "../../app/roles.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Section } from "../../components/Section.tsx";
import { Tag } from "../../components/Tag.tsx";
import { toast } from "../../components/toast.ts";
import { strings } from "../../strings/index.ts";
import { CONTACTS_KEY } from "../contacts/queries.ts";
import { DEMO_KEY } from "../demo/queries.ts";
import { CALLS_KEY, SHARING, sharingQuery } from "./queries.ts";
import { ShareDialog } from "./ShareDialog.tsx";
import { sharingState } from "./sharing.ts";

const { sharing } = strings.demo;
const HEADING = "public-demo";

interface PublicDemoProps {
  callId: string;
  isUnfinished: boolean;
}

/** Only an owner decides what strangers may hear, so nobody else even asks. */
export function PublicDemo(props: PublicDemoProps) {
  return OWNER.includes(useUser().role) ? <SharingSection {...props} /> : null;
}

function SharingSection({ callId, isUnfinished }: PublicDemoProps) {
  const query = useQuery(sharingQuery(callId, isUnfinished));
  const { data, error } = query;
  const state = data && sharingState(data);
  // Whether this business has a demo at all is not known before the first answer.
  if (state === "none" || (!data && (!error || isMissing(error)))) return null;
  return (
    <Section
      title={sharing.title}
      headingId={HEADING}
      aside={state === "shown" && <Tag tone="good" text={sharing.shared} />}
    >
      <QueryView query={query}>
        {(facts) =>
          facts.is_shared ? (
            <Shared callId={callId} whyNot={facts.why_not} />
          ) : (
            <NotShared callId={callId} {...facts} />
          )
        }
      </QueryView>
    </Section>
  );
}

function NotShared({ callId, why_not, has_agreed }: Schemas["Sharing"] & { callId: string }) {
  const [isAsking, setIsAsking] = useState(false);
  const refresh = useRefresh();
  if (why_not) return <Reason whyNot={why_not} />;
  return (
    <div className="stack">
      <p>{sharing.onlyTeam}</p>
      <Button onClick={() => setIsAsking(true)}>{sharing.share}</Button>
      {isAsking && (
        <ShareDialog
          callId={callId}
          hasAgreed={has_agreed}
          onShared={async () => {
            await refresh();
            toast(sharing.done, HEADING);
          }}
          onClose={() => setIsAsking(false)}
        />
      )}
    </div>
  );
}

/** Taking a call back needs no question, because it only makes things more private. */
function Shared({ callId, whyNot }: { callId: string; whyNot: Schemas["CannotShare"] | null }) {
  const refresh = useRefresh();
  const stop = useSubmit({
    send: () => api("delete", SHARING, { path: { call_id: callId } }),
    onSuccess: async () => {
      await refresh();
      toast(sharing.stopped, HEADING);
    },
  });
  return (
    <div className="stack">
      {whyNot ? (
        <>
          <p>{sharing.notShown}</p>
          <Reason whyNot={whyNot} />
        </>
      ) : (
        <p>{sharing.whatIsShared}</p>
      )}
      <div className="actions">
        {!whyNot && (
          <Link className="text-link" href={urlOf("/demo", { query: { call: callId } })}>
            {sharing.open}
          </Link>
        )}
        <Button isBusy={stop.isBusy} onClick={() => stop.submit()}>
          {sharing.stop}
        </Button>
      </div>
      <ErrorNotice error={stop.error} />
    </div>
  );
}

function Reason({ whyNot }: { whyNot: Schemas["CannotShare"] }) {
  return whyNot === "no_demo" ? null : <p className="muted">{sharing.whyNot[whyNot]}</p>;
}

/** Sharing also saves or ends the contact's agreement. */
function useRefresh(): () => Promise<unknown> {
  const client = useQueryClient();
  return () =>
    Promise.all(
      [CALLS_KEY, CONTACTS_KEY, DEMO_KEY].map((queryKey) => client.invalidateQueries({ queryKey })),
    );
}
