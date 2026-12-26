import type { Schemas } from "../../api/client.ts";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { formatCount } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import type { AmountKey, Draft, DraftProblem } from "./lines.ts";

const { lines: text } = strings.approvals;

interface LedgerEditorProps {
  /** The form in the decision bar, so that Enter saves. */
  form: string;
  drafts: readonly Draft[];
  amountKey: AmountKey;
  /** By the draft's key. */
  problems: ReadonlyMap<number, DraftProblem>;
  catalogue: readonly Schemas["ProductDetail"][] | undefined;
  /** The line that takes the focus. */
  selected: number;
  onChange: (drafts: Draft[]) => void;
}

/** The same lines as inputs. What was said about them stays above. */
export function LedgerEditor(props: LedgerEditorProps) {
  const { form, drafts, amountKey, problems, catalogue, selected, onChange } = props;
  return (
    <div className="ledger-editor">
      <table className="ledger">
        <caption className="visually-hidden">{text.caption}</caption>
        <thead>
          <tr>
            <th className="amount">{text.amount[amountKey]}</th>
            <th>{text.item}</th>
            <th>{text.stock}</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {drafts.map((draft, index) => (
            <EditedLine
              key={draft.key}
              {...{ form, draft, index, catalogue }}
              problem={problems.get(draft.key)}
              takesFocus={index === selected}
              onChange={(change) => onChange(drafts.with(index, { ...draft, ...change }))}
              onRemove={() => onChange(drafts.toSpliced(index, 1))}
            />
          ))}
        </tbody>
      </table>
      <Button
        look="bare"
        size="small"
        onClick={() =>
          onChange([
            ...drafts,
            { key: Math.max(-1, ...drafts.map(({ key }) => key)) + 1, productId: "", amount: "" },
          ])
        }
      >
        {text.add}
      </Button>
    </div>
  );
}

interface EditedLineProps {
  form: string;
  draft: Draft;
  index: number;
  catalogue: readonly Schemas["ProductDetail"][] | undefined;
  problem: DraftProblem | undefined;
  takesFocus: boolean;
  onChange: (change: Partial<Draft>) => void;
  onRemove: () => void;
}

function EditedLine(props: EditedLineProps) {
  const { form, draft, index, catalogue = [], problem, takesFocus, onChange, onRemove } = props;
  const product = catalogue.find(({ id }) => id === draft.productId);
  const name = product?.name ?? text.itemOf(index + 1);
  const problemId = `line-problem-${String(draft.key)}`;
  const describe = (isWrong: boolean) => ({
    form,
    "aria-invalid": isWrong || undefined,
    "aria-describedby": isWrong ? problemId : undefined,
  });
  return (
    <tr>
      <td className="amount">
        <input
          {...describe(Boolean(problem?.amount))}
          autoFocus={takesFocus}
          inputMode="numeric"
          autoComplete="off"
          maxLength={9}
          aria-label={text.amountOf(name)}
          value={draft.amount}
          onFocus={({ target }) => target.select()}
          onChange={({ target }) => onChange({ amount: target.value })}
        />
      </td>
      <td className="choose">
        <select
          {...describe(Boolean(problem?.product))}
          aria-label={text.itemOf(index + 1)}
          value={product ? draft.productId : ""}
          onChange={({ target }) => onChange({ productId: target.value })}
        >
          <option value="">{text.choose}</option>
          {catalogue.map(({ id, name: label, unit }) => (
            <option key={id} value={id}>
              {`${label} (${unit})`}
            </option>
          ))}
        </select>
        {problem && (
          <p id={problemId} className="problem small">
            {[problem.product, problem.amount].filter(Boolean).join(" ")}
          </p>
        )}
      </td>
      <td className="stock">
        {product && <span className="muted">{text.inStock(formatCount(product.available))}</span>}
      </td>
      <td className="mark">
        <Button look="bare" isIcon aria-label={text.remove(name)} onClick={onRemove}>
          <Icon name="close" />
        </Button>
      </td>
    </tr>
  );
}
