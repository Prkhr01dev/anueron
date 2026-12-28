import { useEffect, useRef } from "react";
import type { Schemas } from "../../api/client.ts";
import { useIsPhone } from "../../app/useIsPhone.ts";
import { Tag } from "../../components/Tag.tsx";
import { formatChange, formatCount } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { StatusTag } from "../evidence/CapturedValues.tsx";
import { amountText, type AmountKey } from "./lines.ts";
import { StockBar } from "./StockBar.tsx";
import type { NamedLine } from "./useNamedLines.ts";

const text = strings.approvals.lines;

interface LedgerProps {
  proposal: Schemas["ProposalDetail"];
  lines: readonly NamedLine[];
  amountKey: AmountKey;
  selected: number;
  onSelect: (line: number) => void;
  /** Selects it and plays its words. */
  onHear: (line: number) => void;
}

/** What was asked for, line by line, with the stock that approving would leave. */
export function Ledger(props: LedgerProps) {
  const { proposal, lines, amountKey, selected, onSelect, onHear } = props;
  const isOpen = !proposal.decision;
  const marked = useRef<HTMLTableRowElement>(null);
  // A phone has no column of its own to move: it would lose the sentence above.
  const isPhone = useIsPhone();
  useEffect(() => {
    if (!isPhone) marked.current?.scrollIntoView({ block: "nearest" });
  }, [selected, isPhone]);
  return (
    <table className="ledger">
      <caption className="visually-hidden">{text.caption}</caption>
      <thead>
        <tr>
          <th className="amount">{text.amount[amountKey]}</th>
          <th>{text.item}</th>
          <th>{isOpen ? text.ifApproved : text.stock}</th>
          <th>
            <span className="visually-hidden">{text.status}</span>
          </th>
        </tr>
      </thead>
      <tbody>
        {lines.map((line, index) => (
          <tr
            key={index}
            ref={index === selected ? marked : undefined}
            className={index === selected ? "on" : undefined}
            onClick={() => onSelect(index)}
          >
            <td className="amount">
              <button
                type="button"
                aria-pressed={index === selected}
                aria-label={text.playProof(
                  amountText(line.amount, line.unit, amountKey) ?? text.unclear,
                )}
                onClick={() => onHear(index)}
              >
                {line.amount === null ? "?" : numberText(line.amount, amountKey)}
              </button>
            </td>
            <td>
              <strong>{line.name ?? text.unknown}</strong>{" "}
              <span className="faint">{line.unit}</span>
            </td>
            <td className="stock">
              <Stock line={line} preview={isOpen ? proposal.preview : null} />
            </td>
            <td className="mark">
              <Mark line={line} amountKey={amountKey} />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function numberText(amount: number, amountKey: AmountKey): string {
  return amountKey === "change" ? formatChange(amount) : formatCount(amount);
}

interface StockProps {
  line: NamedLine;
  preview: Schemas["ProposalDetail"]["preview"];
}

/** The server works out what approving leaves. Without that, only what is there now is shown. */
function Stock({ line: { productId, available }, preview }: StockProps) {
  const effect = preview?.effects.find(({ item_id }) => item_id === productId);
  if (effect) return <StockChange {...effect} />;
  return available === null ? null : (
    <span className="muted">{text.inStock(formatCount(available))}</span>
  );
}

export function StockChange({ before, after }: { before: number; after: number }) {
  if (after < 0) {
    return (
      <Tag
        tone="danger"
        icon="warning"
        text={text.short(formatCount(Math.max(before, 0)), formatCount(-after))}
      />
    );
  }
  return (
    <span className="stock-change">
      <StockBar before={before} after={after} />
      <span className="muted small">
        {text.from(formatCount(before))}
        <strong>{formatCount(after)}</strong>
      </span>
    </span>
  );
}

function Mark({ line, amountKey }: { line: NamedLine; amountKey: AmountKey }) {
  const { before, evidence } = line;
  if (before) {
    const was = before.amount === null ? text.unclear : numberText(before.amount, amountKey);
    return <Tag icon="check" text={text.setByPerson(was)} />;
  }
  return evidence ? <StatusTag status={evidence.status} /> : <Tag icon="check" text={text.added} />;
}
