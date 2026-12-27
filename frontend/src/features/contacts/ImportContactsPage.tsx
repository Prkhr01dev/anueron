import { FileImport } from "../../components/FileImport.tsx";
import { Icon } from "../../components/Icon.tsx";
import { Page } from "../../components/Page.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";

const { contacts } = strings;

export function ImportContactsPage() {
  return (
    <Page
      title={contacts.import}
      intro={contacts.importIntro}
      back={{ href: "/contacts", label: contacts.title }}
    >
      <FileImport kind="contacts" />
      <Section title={contacts.consentTitle}>
        <ul className="consent-rules">
          {contacts.consentRules.map((rule) => (
            <li key={rule}>
              <Icon name="check" />
              {rule}
            </li>
          ))}
        </ul>
      </Section>
    </Page>
  );
}
