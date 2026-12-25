import { useQueryClient } from "@tanstack/react-query";
import { api } from "../../api/client.ts";
import { CsvImport } from "../../components/CsvImport.tsx";
import { Page } from "../../components/Page.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";
import { CONTACTS_KEY } from "./queries.ts";

const { contacts } = strings;

export function ImportContactsPage() {
  const client = useQueryClient();
  return (
    <Page
      title={contacts.import}
      intro={contacts.importIntro}
      back={{ href: "/contacts", label: contacts.title }}
    >
      <CsvImport
        hint={contacts.importHint}
        rules={contacts.importRules}
        done={{ href: "/contacts", label: contacts.viewAll }}
        send={(body, dry_run) =>
          api("post", "/api/v1/contacts/import", { query: { dry_run }, body })
        }
        onImported={() => client.invalidateQueries({ queryKey: CONTACTS_KEY })}
      />
      <Section title={contacts.consentTitle}>
        <ul className="bullets">
          {contacts.consentRules.map((rule) => (
            <li key={rule}>{rule}</li>
          ))}
        </ul>
      </Section>
    </Page>
  );
}
