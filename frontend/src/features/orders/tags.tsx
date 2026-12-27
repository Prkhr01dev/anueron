import type { Schemas } from "../../api/client.ts";
import type { IconName } from "../../components/Icon.tsx";
import { Tag, type Tone } from "../../components/Tag.tsx";
import { strings } from "../../strings/index.ts";
import { dueOf } from "./due.ts";

type Order = Schemas["OrderDetail"];

const STAGES: Record<Order["stage"], { tone: Tone; icon: IconName }> = {
  to_prepare: { tone: "neutral", icon: "products" },
  ready: { tone: "info", icon: "check" },
  handed_over: { tone: "good", icon: "verified" },
};

export function StageTag({ stage }: Pick<Order, "stage">) {
  return <Tag {...STAGES[stage]} text={strings.orders.stages[stage]} />;
}

/** Late, due today and unclear stand out. Any other day is only text. */
export function DueTag({ order }: { order: Order }) {
  const { kind, text } = dueOf(order);
  if (kind === "late") return <Tag tone="danger" icon="warning" text={text} />;
  if (kind === "today") return <Tag tone="attention" icon="clock" text={text} />;
  if (kind === "unclear") return <Tag tone="attention" text={text} />;
  return <span className={kind === "none" ? "faint no-wrap" : "no-wrap"}>{text}</span>;
}
