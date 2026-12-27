import { TextArea, TextField } from "../../components/Field.tsx";
import { strings } from "../../strings/index.ts";
import type { Limits, QuestionDraft } from "./draft.ts";

const { playbooks } = strings;

interface LimitFieldsProps {
  type: QuestionDraft["type"];
  limits: Limits;
  problemOf: (field: string) => string | undefined;
  onChange: (part: Partial<Limits>) => void;
}

/** The limits this kind of answer has. The bounds are those of `backend/app/playbooks/spec.py`. */
export function LimitFields({ type, limits, problemOf, onChange }: LimitFieldsProps) {
  switch (type) {
    case "text":
      return (
        <WholeNumber
          label={playbooks.maxLength}
          problem={problemOf("max_length")}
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
            problem={problemOf("min")}
            type="number"
            step="any"
            required
            value={limits.min}
            onChange={(min) => onChange({ min })}
          />
          <TextField
            label={playbooks.max}
            problem={problemOf("max")}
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
          problem={problemOf("options")}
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
          problem={problemOf("within_days")}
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
            problem={problemOf("max_items")}
            max={50}
            value={limits.maxItems}
            onChange={(maxItems) => onChange({ maxItems })}
          />
          <WholeNumber
            label={playbooks.maxQuantity}
            problem={problemOf("max_quantity")}
            max={100_000}
            value={limits.maxQuantity}
            onChange={(maxQuantity) => onChange({ maxQuantity })}
          />
        </>
      );
    case "address":
      return null;
  }
}

interface WholeNumberProps {
  label: string;
  problem: string | undefined;
  max: number;
  value: string;
  onChange: (value: string) => void;
}

function WholeNumber(props: WholeNumberProps) {
  return <TextField type="number" min={1} step={1} required {...props} />;
}
