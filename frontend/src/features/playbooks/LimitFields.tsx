import { TextArea, TextField } from "../../components/Field.tsx";
import { strings } from "../../strings/index.ts";
import type { Limits, QuestionDraft } from "./draft.ts";

const { playbooks } = strings;

interface LimitFieldsProps {
  type: QuestionDraft["type"];
  limits: Limits;
  onChange: (part: Partial<Limits>) => void;
}

/** The limits this kind of answer has. The bounds are those of `backend/app/playbooks/spec.py`. */
export function LimitFields({ type, limits, onChange }: LimitFieldsProps) {
  switch (type) {
    case "text":
      return (
        <WholeNumber
          label={playbooks.maxLength}
          max={2000}
          value={limits.maxLength}
          onChange={(maxLength) => onChange({ maxLength })}
        />
      );
    case "number":
      return (
        <>
          <TextField
            label={playbooks.min}
            type="number"
            step="any"
            required
            value={limits.min}
            onChange={(min) => onChange({ min })}
          />
          <TextField
            label={playbooks.max}
            type="number"
            step="any"
            required
            value={limits.max}
            onChange={(max) => onChange({ max })}
          />
        </>
      );
    case "choice":
      return (
        <TextArea
          label={playbooks.options}
          hint={playbooks.onePerLine}
          required
          value={limits.options}
          onChange={(options) => onChange({ options })}
        />
      );
    case "date":
      return (
        <WholeNumber
          label={playbooks.withinDays}
          max={365}
          value={limits.withinDays}
          onChange={(withinDays) => onChange({ withinDays })}
        />
      );
    case "line_items":
      return (
        <>
          <WholeNumber
            label={playbooks.maxItems}
            max={50}
            value={limits.maxItems}
            onChange={(maxItems) => onChange({ maxItems })}
          />
          <WholeNumber
            label={playbooks.maxQuantity}
            max={100_000}
            value={limits.maxQuantity}
            onChange={(maxQuantity) => onChange({ maxQuantity })}
          />
        </>
      );
  }
}

interface WholeNumberProps {
  label: string;
  max: number;
  value: string;
  onChange: (value: string) => void;
}

function WholeNumber(props: WholeNumberProps) {
  return <TextField type="number" min={1} step={1} required {...props} />;
}
