import { problemOf } from "../../api/fieldNames.ts";
import { TextArea, TextField } from "../../components/Field.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { RadioCards } from "../../components/ui/RadioCards.tsx";
import { strings } from "../../strings/index.ts";
import { CheckboxGroup } from "./CheckboxGroup.tsx";
import type { Spec } from "./draft.ts";
import type { DraftPartProps } from "./DraftForm.tsx";
import { FormPart } from "./FormPart.tsx";
import { DIRECTION_ICONS } from "./looks.ts";
import { ABOUT_ID, WORDS_ID } from "./parts.ts";

const { playbooks } = strings;
const DIRECTIONS = Object.keys(playbooks.directions) as Spec["direction"][];

export function ConversationFields({ draft, onChange, problems }: DraftPartProps) {
  const { languages } = draft;
  return (
    <>
      <FormPart id={ABOUT_ID} title={playbooks.about}>
        <TextField
          label={playbooks.name}
          problem={problemOf(problems, "name")}
          required
          maxLength={500}
          value={draft.name}
          onChange={(name) => onChange({ name })}
        />
        <TextArea
          label={playbooks.goal}
          problem={problemOf(problems, "goal")}
          required
          maxLength={500}
          value={draft.goal}
          onChange={(goal) => onChange({ goal })}
        />
        <RadioCards
          label={playbooks.direction}
          className="sm:grid-cols-3"
          options={DIRECTIONS.map((value) => ({
            value,
            label: playbooks.directions[value],
            icon: DIRECTION_ICONS[value],
          }))}
          value={draft.direction}
          onChange={(direction) => onChange({ direction })}
        />
      </FormPart>
      <FormPart id={WORDS_ID} title={playbooks.words}>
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
        <CheckboxGroup
          label={playbooks.spokenLanguages}
          names={playbooks.languages}
          chosen={languages}
          onChange={(languages) => onChange({ languages })}
        />
        {languages[0] && languages.length > 1 && (
          <div className="grid justify-items-start gap-2">
            <span className="font-semibold">{playbooks.openingLanguage}</span>
            <Segmented
              label={playbooks.openingLanguage}
              // In a fixed order, or the choices would trade places when one is pressed.
              options={languages.toSorted().map((value) => ({
                value,
                label: playbooks.languages[value],
              }))}
              value={languages[0]}
              // The first language is the one the opening is spoken in.
              onChange={(first) =>
                onChange({ languages: [first, ...languages.filter((it) => it !== first)] })
              }
            />
          </div>
        )}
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
      </FormPart>
    </>
  );
}
