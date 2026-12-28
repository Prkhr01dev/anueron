import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { ErrorNotice, Notice } from "../../components/Notice.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { formatDayTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { DispatchDialog } from "./DispatchDialog.tsx";
import { HowItLeft } from "./HowItLeft.tsx";
import { ORDER_ID } from "./queries.ts";
import { useStageChange } from "./useStageChange.ts";

const { orders } = strings;

type Order = Schemas["OrderDetail"];
type Stage = Order["stage"];

const STAGES: readonly Stage[] = ["to_prepare", "ready", "handed_over"];

/** How far the order is, what comes next, and the buttons that say it is done. */
export function OrderProgress({ order }: { order: Order }) {
  const { stage, steps } = order;
  const { submit, isBusy, error, isStale } = useStageChange(ORDER_ID);
  // As it was when the dialog opened: a refresh meanwhile must not change what is decided on.
  const [leaving, setLeaving] = useState<Order | null>(null);
  const [wasStale, setWasStale] = useState(false);
  const later = STAGES.slice(STAGES.indexOf(stage) + 1);
  // What a wrong step is undone to: where the order was before it came this far.
  const before = steps.findLast((step) => STAGES.indexOf(step.stage) < STAGES.indexOf(stage));
  const back = before?.stage === "ready" ? "ready" : "to_prepare";

  function change(next: Stage): void {
    setWasStale(false);
    if (next === "handed_over") setLeaving(order);
    else submit({ order, stage: next });
  }

  return (
    <section className="card" aria-label={orders.stage}>
      <Track order={order} />
      {stage === "handed_over" && (
        <HowItLeft dispatch={order.dispatch} onChange={() => change("handed_over")} />
      )}
      <p>
        <strong>{orders.next[stage]}</strong> <span className="muted">{orders.onlyNoted}</span>
      </p>
      {isStale || wasStale ? (
        <Notice tone="attention">{orders.changedMeanwhile}</Notice>
      ) : (
        <ErrorNotice error={error} />
      )}
      <div className="actions">
        {later.map((next, index) => (
          <Button
            key={next}
            look={index === 0 ? "dark" : "quiet"}
            isBusy={isBusy}
            onClick={() => change(next)}
          >
            {orders.mark[next]}
          </Button>
        ))}
        {stage !== "to_prepare" && (
          <Button isBusy={isBusy} onClick={() => change(back)}>
            {orders.back(orders.stages[back])}
          </Button>
        )}
      </div>
      {steps.some(isCorrection) && (
        <details>
          <summary>{orders.history(steps.length)}</summary>
          <ol className="lines">
            {steps.map((step) => (
              <li key={step.created_at}>
                <span>{orders.stages[step.stage]}</span>
                <span className="muted">
                  <PlainText text={orders.by(step.set_by, formatDayTime(step.created_at))} />
                </span>
              </li>
            ))}
          </ol>
        </details>
      )}
      {leaving && (
        <DispatchDialog
          order={leaving}
          focusId={ORDER_ID}
          onStale={() => setWasStale(true)}
          onClose={() => setLeaving(null)}
        />
      )}
    </section>
  );
}

/** A step back. Without one, the track already shows every step. */
function isCorrection({ stage }: Order["steps"][number], index: number, all: Order["steps"]) {
  const before = all[index - 1];
  return before !== undefined && STAGES.indexOf(stage) < STAGES.indexOf(before.stage);
}

/** The approval, then each stage with who said so. */
function Track({ order: { stage, steps, approved_by, created_at } }: { order: Order }) {
  return (
    <ol className="track">
      <TrackStep name={orders.approved} isDone step={{ set_by: approved_by, created_at }} />
      {STAGES.slice(1).map((name) => {
        const isDone = STAGES.indexOf(name) <= STAGES.indexOf(stage);
        const step = isDone ? steps.findLast((each) => each.stage === name) : undefined;
        return <TrackStep key={name} name={orders.stages[name]} isDone={isDone} step={step} />;
      })}
    </ol>
  );
}

interface TrackStepProps {
  name: string;
  isDone: boolean;
  step: Pick<Order["steps"][number], "set_by" | "created_at"> | undefined;
}

function TrackStep({ name, isDone, step }: TrackStepProps) {
  return (
    <li className={isDone ? "done" : undefined}>
      <Icon name={isDone ? "check" : "unsaid"} />
      <strong>{name}</strong>
      <span className="muted small">
        {step ? (
          <PlainText text={orders.by(step.set_by, formatDayTime(step.created_at))} />
        ) : isDone ? (
          orders.skipped
        ) : (
          orders.notYet
        )}
      </span>
    </li>
  );
}
