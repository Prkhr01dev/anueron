import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { announce } from "../../app/announce.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { ConfirmDialog } from "../../components/ConfirmDialog.tsx";
import { Page } from "../../components/Page.tsx";
import { PagedList } from "../../components/PagedList.tsx";
import { Tag } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";
import { CONTACTS_KEY } from "./queries.ts";

type Contact = Schemas["ContactSummary"];

const { contacts } = strings;

export function ContactsPage() {
  const [stopping, setStopping] = useState<Contact | null>(null);
  const isOwner = useUser().role === "owner";
  return (
    <Page
      title={contacts.title}
      intro={contacts.intro}
      aside={
        isOwner && (
          <Link className="button quiet" href="/contacts/import">
            {contacts.import}
          </Link>
        )
      }
    >
      <PagedList
        label={contacts.title}
        empty={contacts.empty}
        queryKey={[...CONTACTS_KEY, "list"]}
        load={(cursor, signal) => api("get", "/api/v1/contacts", { query: cursor, signal })}
      >
        {(contact) => <ContactRow contact={contact} onStop={() => setStopping(contact)} />}
      </PagedList>
      {stopping && <StopContacting contact={stopping} onClose={() => setStopping(null)} />}
    </Page>
  );
}

/** Two contacts can share a name, so the digits always go with it. */
function describe({ name, phone_last4 }: Contact): string {
  const phone = contacts.phone(phone_last4);
  return name ? `${name} (${phone})` : phone;
}

function ContactRow({ contact, onStop }: { contact: Contact; onStop: () => void }) {
  const { name, kind, phone_last4, consents, is_suppressed } = contact;
  return (
    <div className="list-row">
      <span className="list-main">
        <strong id={contact.id} tabIndex={-1}>
          {name ?? contacts.unnamed}
        </strong>
        <span className="muted">
          {contacts.kinds[kind]} · {contacts.phone(phone_last4)}
        </span>
      </span>
      <span className="row-side">
        {consents.length === 0 && <Tag text={contacts.noConsent} />}
        {consents.map((purpose) => (
          <Tag key={purpose} tone="info" text={contacts.consents[purpose]} />
        ))}
        {is_suppressed ? (
          <Tag tone="danger" text={contacts.suppressed} />
        ) : (
          <Button aria-label={contacts.suppressLabel(describe(contact))} onClick={onStop}>
            {contacts.suppress}
          </Button>
        )}
      </span>
    </div>
  );
}

function StopContacting({ contact, onClose }: { contact: Contact; onClose: () => void }) {
  const client = useQueryClient();
  return (
    <ConfirmDialog
      title={contacts.suppressTitle(describe(contact))}
      text={contacts.suppressText}
      confirm={contacts.suppress}
      send={() =>
        api("post", "/api/v1/contacts/{contact_id}/suppress", { path: { contact_id: contact.id } })
      }
      onSuccess={async () => {
        await client.invalidateQueries({ queryKey: CONTACTS_KEY });
        announce(contacts.suppressedNow(describe(contact)), contact.id);
      }}
      onClose={onClose}
    />
  );
}
