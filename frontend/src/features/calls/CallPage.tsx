import { useQuery } from "@tanstack/react-query";
import { urlOf, type Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useIsPhone } from "../../app/useIsPhone.ts";
import { Facts } from "../../components/Facts.tsx";
import { isUnnamed } from "../../components/initials.ts";
import { Notice } from "../../components/Notice.tsx";
import { Page } from "../../components/Page.tsx";
import { RecordPage } from "../../components/RecordPage.tsx";
import { Section } from "../../components/Section.tsx";
import { toast } from "../../components/toast.ts";
import { formatDateTime, formatPaise } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { ProposalStatusTag } from "../approvals/ProposalStatusTag.tsx";
import { NameForm } from "../contacts/NameForm.tsx";
import { CapturedValues } from "../evidence/CapturedValues.tsx";
import { orderOfQuery } from "../orders/queries.ts";
import { planQuery } from "../plan/queries.ts";
import { isBeingRead, isLive, isSettling } from "./callState.ts";
import { CallStateTag } from "./CallStateTag.tsx";
import { Conversation } from "./Conversation.tsx";
import { Headline, HEADLINE_ID } from "./Headline.tsx";
import { PublicDemo } from "./PublicDemo.tsx";
import { callQuery } from "./queries.ts";

const { calls, evidence } = strings;
const REFRESH_MS = 4_000;

type Call = Schemas["CallDetail"];

export function CallPage({ id }: { id: string }) {
  const query = useQuery({
    ...callQuery(id),
    refetchInterval: ({ state }) => (state.data && isUnfinished(state.data) ? REFRESH_MS : false),
  });
  return (
    <RecordPage
      query={query}
      missing={{ name: calls.call, list: { href: "/calls", label: calls.title } }}
    >
      {(call) => <CallView call={call} />}
    </RecordPage>
  );
}

function isUnfinished(call: Call): boolean {
  return isSettling(call) || isBeingRead(call) || call.paused_by !== null;
}

/** Something to hear or read. A call that nobody answered has neither. */
function hasContent({ recording_ms, transcript, values }: Call): boolean {
  return recording_ms !== null || transcript.length > 0 || values.length > 0;
}

function CallView({ call }: { call: Call }) {
  const code = call.failed_job && calls.failureCode(call.failed_job.error);
  const { id, proposals, state, failed_job, paused_by, values } = call;
  const isPhone = useIsPhone();
  const publicDemo = <PublicDemo callId={id} isUnfinished={isUnfinished(call)} />;
  return (
    <Page
      // The sentence below has the name, and a phone's bar has no room for it.
      title={isPhone ? calls.call : call.contact_name}
      tab={calls.call}
      back={{ href: "/calls", label: calls.title }}
      aside={<CallStateTag state={state} />}
    >
      <Headline call={call} isUnfinished={isUnfinished(call)} />
      {isUnnamed(call.contact_name) && <Naming call={call} />}
      <ManagerNote call={call} />
      {paused_by ? (
        <Notice tone="attention">{calls.paused[paused_by]}</Notice>
      ) : (
        isUnfinished(call) && <Notice>{calls.settling}</Notice>
      )}
      {state === "dial_unknown" && <Notice tone="danger">{calls.outcomeUnknown}</Notice>}
      {failed_job && (
        <Notice tone="danger">
          <p>{calls.failed(failed_job.kind, failed_job.error)}</p>
          <p>{calls.afterFailure(failed_job.kind)}</p>
          {code && <p className="small">{code}</p>}
        </Notice>
      )}
      {call.opt_out && <OptOut {...call.opt_out} />}
      {proposals.map((proposal) => (
        <Request key={proposal.id} {...proposal} />
      ))}
      {isUnfinished(call) || hasContent(call) ? (
        <div className="two-columns">
          <Conversation call={call} isSettling={isSettling(call)} />
          <div className="column">
            <Section title={evidence.title}>
              {isUnfinished(call) && values.length === 0 ? (
                <p className="muted">{evidence.later}</p>
              ) : (
                <CapturedValues callId={id} values={values} />
              )}
            </Section>
            <Section title={calls.about}>
              <About call={call} />
            </Section>
            {publicDemo}
          </div>
        </div>
      ) : (
        <div className="narrow column">
          <Section title={calls.about}>
            <p className="muted">{calls.nothingKept}</p>
            <About call={call} />
          </Section>
          {publicDemo}
        </div>
      )}
    </Page>
  );
}

/** Gives the caller a name, or corrects it. A call in the browser has no contact to name. */
function Naming({ call: { contact_id, contact_name } }: { call: Call }) {
  if (!contact_id) return null;
  // Once there is a name, the button and its note stand elsewhere.
  const isFirst = isUnnamed(contact_name);
  return (
    <NameForm
      id={contact_id}
      name={contact_name}
      who={contact_name}
      titleId={HEADLINE_ID}
      mayChange
      {...(isFirst && { onSaved: () => toast(strings.naming.saved) })}
    />
  );
}

/** Whether the manager answered. The record can come long after the call, so without it: nothing. */
function ManagerNote({
  call: { manager_answered: answered, contact_id: contact },
}: {
  call: Call;
}) {
  if (answered === null) return null;
  if (answered) return <Notice>{calls.manager.tookNote}</Notice>;
  return (
    <Notice tone="attention">
      {calls.manager.missed}{" "}
      {contact && (
        <Link className="text-link" href={urlOf("/contacts", { query: { id: contact } })}>
          {calls.openContact}
        </Link>
      )}
    </Notice>
  );
}

/** The contact asked for no more calls. The words can be heard in the conversation below. */
function OptOut({ effect, is_certain, quotes }: Schemas["CallOptOut"]) {
  return (
    <Notice tone="attention">
      <p>
        <strong>{is_certain ? calls.optOut.asked : calls.optOut.unsure}</strong>{" "}
        {calls.optOut.effects[effect]}
      </p>
      {quotes.map(({ utterance_id, text }) => (
        <p key={utterance_id}>“{text}”</p>
      ))}
    </Notice>
  );
}

/** The way to what the call led to. The sentence above says what it is. */
function Request({ id, status }: Schemas["CallProposal"]) {
  const isOpen = status === "ready" || status === "needs_review";
  const { data: order } = useQuery({ ...orderOfQuery(id), enabled: status === "approved" });
  return (
    <div className="actions">
      <ProposalStatusTag status={status} />
      <Link
        className={isOpen ? "button dark" : "button quiet"}
        href={href("/approvals/:id", { id })}
      >
        {calls.openRequest}
      </Link>
      {order && (
        <Link className="button quiet" href={href("/orders/:id", { id: order.id })}>
          {strings.orders.view}
        </Link>
      )}
    </div>
  );
}

function About({ call }: { call: Call }) {
  const { started_at, cost_paise, contact_id: contact } = call;
  // A free account pays nothing for its call, so it is not told what the call cost us.
  const isPaid = useQuery(planQuery).data?.kind === "full";
  const cost = isPaid && cost_paise !== null ? formatPaise(cost_paise) : null;
  return (
    <Facts
      facts={{
        [calls.contact]: contact && (
          <>
            <Link className="text-link" href={urlOf("/contacts", { query: { id: contact } })}>
              {call.contact_name}
            </Link>
            <br />
            {!isUnnamed(call.contact_name) && (
              <div className="my-1">
                <Naming call={call} />
              </div>
            )}
            <Link className="text-link small" href={urlOf("/calls", { query: { contact } })}>
              {calls.allTheirs}
            </Link>
          </>
        ),
        [calls.playbookLabel]: calls.playbook(call.playbook, call.playbook_version),
        [calls.direction]: calls.directions[call.direction],
        [calls.source]: calls.sources[call.source],
        [calls.started]: started_at ? formatDateTime(started_at) : calls.notStarted,
        // Until a call ends, the server keeps the most it could cost.
        [calls.cost]: cost && (isLive(call.state) ? calls.upTo(cost) : cost),
      }}
    />
  );
}
