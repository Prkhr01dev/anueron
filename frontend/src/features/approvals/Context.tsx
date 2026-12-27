import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { api, urlOf, type Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Bones } from "../../components/Bones.tsx";
import { Icon } from "../../components/Icon.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { formatAmount, formatShortDay, humanise, todayInIndia } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { CONTACTS_KEY } from "../contacts/queries.ts";
import { NotificationList } from "../notifications/NotificationList.tsx";
import { ORDERS_KEY } from "../orders/queries.ts";

const { approvals, notifications } = strings;
const EARLIER_SHOWN = 5;

type Message = Schemas["PlannedMessage"];

/** Everything that helps to decide, but that a decision never waits for. */
export function Context({ proposal }: { proposal: Schemas["ProposalDetail"] }) {
  const { contact_id: contactId, decision } = proposal;
  const isApproved = decision?.decision === "approved";
  return (
    <>
      <Part title={isApproved ? approvals.done : approvals.effect}>
        {decision?.decision === "declined" ? (
          <p className="muted">{approvals.notDone}</p>
        ) : (
          <Steps
            action={proposal.action}
            messages={proposal.planned_messages}
            isDone={isApproved}
          />
        )}
        {isApproved && <NotificationList notifications={proposal.notifications} />}
      </Part>
      {contactId ? (
        <>
          <EarlierOrders contactId={contactId} proposalId={proposal.id} />
          <Contact id={contactId} />
        </>
      ) : (
        <Part title={approvals.contact}>
          <p className="muted">{approvals.notSaved}</p>
        </Part>
      )}
    </>
  );
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h3>{title}</h3>
      {children}
    </section>
  );
}

interface StepsProps {
  action: string;
  messages: readonly Message[];
  /** Before the approval nothing may look as if it had happened. */
  isDone: boolean;
}

function Steps({ action, messages, isDone }: StepsProps) {
  const words = Object.hasOwn(approvals.actions, action) ? approvals.actions[action] : undefined;
  const reached = messages.filter(({ reason }) => reason === null);
  return (
    <ol className="next">
      {(words?.steps ?? [approvals.otherStep(humanise(action))]).map((step) => (
        <li key={step}>
          <Icon name={isDone ? "check" : "right"} />
          <span>{step}</span>
        </li>
      ))}
      {reached.length > 0 && (
        <li>
          <Icon name="message" />
          <span>
            {approvals.message(
              reached.map(nameOf).join(approvals.sentence.and),
              reached.every(({ status }) => status === "preview"),
            )}
          </span>
        </li>
      )}
      {messages.map(
        (message) =>
          message.reason !== null && (
            <li key={message.recipient} className="muted">
              <Icon name="message" />
              <span>
                {approvals.noMessage(nameOf(message), notifications.reasons[message.reason])}
              </span>
            </li>
          ),
      )}
    </ol>
  );
}

function nameOf({ recipient }: Message): string {
  return notifications.recipients[recipient].toLowerCase();
}

function EarlierOrders({ contactId, proposalId }: { contactId: string; proposalId: string }) {
  const query = useQuery({
    queryKey: [...ORDERS_KEY, "of-contact", contactId],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/orders", {
        // One more to know that there are others, and one because this request may be among them.
        query: { contact: contactId, limit: EARLIER_SHOWN + 2 },
        signal,
      }),
  });
  return (
    <Part title={approvals.earlier}>
      <QueryView query={query} loading={<Bones lines={3} />}>
        {({ items }) => {
          const others = items.filter(({ proposal_id }) => proposal_id !== proposalId);
          const earlier = others.slice(0, EARLIER_SHOWN);
          if (earlier.length === 0) return <p className="muted">{approvals.noEarlier}</p>;
          return (
            <>
              <dl className="pairs">
                {earlier.map(({ id, created_at, lines }) => (
                  <div key={id}>
                    <dt>{formatShortDay(todayInIndia(new Date(created_at)))}</dt>
                    <dd>
                      <Link href={href("/orders/:id", { id })}>
                        {lines.map(lineText).join("; ")}
                      </Link>
                    </dd>
                  </div>
                ))}
              </dl>
              {others.length > EARLIER_SHOWN && (
                <p className="muted small">
                  {approvals.newestShown(EARLIER_SHOWN)}{" "}
                  <Link
                    className="text-link"
                    href={urlOf("/orders", { query: { contact: contactId } })}
                  >
                    {approvals.allOrders}
                  </Link>
                </p>
              )}
            </>
          );
        }}
      </QueryView>
    </Part>
  );
}

function lineText({ product_name, quantity, unit }: Schemas["OrderLineDetail"]): string {
  return `${product_name}, ${formatAmount(quantity, unit)}`;
}

function Contact({ id }: { id: string }) {
  const query = useQuery({
    queryKey: [...CONTACTS_KEY, "one", id],
    queryFn: ({ signal }) => api("get", "/api/v1/contacts", { query: { id: [id] }, signal }),
  });
  const { contactFacts: labels, aiCalls } = approvals;
  return (
    <Part title={approvals.contact}>
      <QueryView query={query} loading={<Bones lines={3} />}>
        {({ items: [contact] }) => {
          if (!contact) return <p className="muted">{approvals.notSaved}</p>;
          const hasAgreed = contact.consents.includes("ai_call");
          const facts: [string, string][] = [
            [labels.name, contact.name ?? strings.contacts.unnamed],
            [labels.phone, approvals.phoneEnds(contact.phone_last4)],
            [
              labels.aiCalls,
              contact.is_suppressed ? aiCalls.stopped : hasAgreed ? aiCalls.agreed : aiCalls.none,
            ],
          ];
          return (
            <dl className="pairs">
              {facts.map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>
                    <PlainText text={value} />
                  </dd>
                </div>
              ))}
            </dl>
          );
        }}
      </QueryView>
    </Part>
  );
}
