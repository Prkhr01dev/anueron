import { problemOf } from "../../api/fieldNames.ts";
import { SelectField, TextArea, TextField } from "../../components/Field.tsx";
import { Section } from "../../components/Section.tsx";
import { knownKey } from "../../keys.ts";
import { strings } from "../../strings/index.ts";
import { CheckboxGroup } from "./CheckboxGroup.tsx";
import type { DraftPartProps } from "./DraftForm.tsx";

const { playbooks } = strings;

export function ConversationFields({ draft, onChange, problems }: DraftPartProps) {
  const { languages } = draft;
  return (
    <Section title={playbooks.about}>
      <TextField
        label={playbooks.name}
        problem={problemOf(problems, "name")}
        required
        maxLength={500}
        value={draft.name}
        onChange={(name) => onChange({ name })}
      />
      <TextField
        label={playbooks.businessName}
        hint={playbooks.businessNameHint}
        title={playbooks.businessNameHint}
        pattern="[^.,:;!?।…]+"
        problem={problemOf(problems, "business_name")}
        required
        maxLength={60}
        value={draft.businessName}
        onChange={(businessName) => onChange({ businessName })}
      />
      <SelectField
        label={playbooks.direction}
        options={Object.entries(playbooks.directions).map(([value, label]) => ({ value, label }))}
        value={draft.direction}
        onChange={(value) =>
          onChange({ direction: knownKey(playbooks.directions, value) ?? draft.direction })
        }
      />
      <TextArea
        label={playbooks.goal}
        problem={problemOf(problems, "goal")}
        required
        maxLength={500}
        value={draft.goal}
        onChange={(goal) => onChange({ goal })}
      />
      <CheckboxGroup
        label={playbooks.spokenLanguages}
        names={playbooks.languages}
        chosen={languages}
        onChange={(languages) => onChange({ languages })}
      />
      <SelectField
        label={playbooks.openingLanguage}
        options={languages.map((value) => ({ value, label: playbooks.languages[value] }))}
        value={languages[0] ?? ""}
        // The first language is the one the opening is spoken in.
        onChange={(value) => {
          const first = knownKey(playbooks.languages, value);
          if (first) onChange({ languages: [first, ...languages.filter((it) => it !== first)] });
        }}
      />
      <TextArea
        label={playbooks.openingLine}
        hint={playbooks.openingHint}
        problem={problemOf(problems, "opening")}
        lang={languages[0]}
        required
        maxLength={500}
        value={draft.opening}
        onChange={(opening) => onChange({ opening })}
      />
      <TextArea
        label={playbooks.handOver}
        hint={playbooks.handOverHint}
        problem={problemOf(problems, "hand_over_when")}
        required
        value={draft.handOverWhen}
        onChange={(handOverWhen) => onChange({ handOverWhen })}
      />
    </Section>
  );
}
