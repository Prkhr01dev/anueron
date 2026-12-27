import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { Icon } from "../../components/Icon.tsx";
import { strings } from "../../strings/index.ts";
import { nextStep, type Step } from "./setup.ts";

const { setup } = strings.home;

/** What a step can do without leaving this page. */
export interface StepActions {
  onDescribe: () => void;
  onAddPeople: () => void;
  onLaunch: () => void;
}

/** Every tick is read from saved records. The page leaves it out once all of them are there. */
export function SetupGuide({ steps, ...actions }: { steps: readonly Step[] } & StepActions) {
  const next = nextStep(steps);
  return (
    <section>
      <h2>{setup.title}</h2>
      <ol className="setup">
        {steps.map((step, index) => (
          <li key={step.name} aria-current={step === next ? "step" : undefined}>
            {step.isDone ? (
              <Icon name="check" />
            ) : (
              <span className="setup-number" aria-hidden="true">
                {index + 1}
              </span>
            )}
            <div>
              <h3>
                {setup.steps[step.name].title}
                <span className="visually-hidden">, {step.isDone ? setup.done : setup.toDo}</span>
              </h3>
              {!step.isDone && <p className="muted small">{setup.steps[step.name].text}</p>}
            </div>
            {step === next && <StepButton step={step} {...actions} />}
          </li>
        ))}
      </ol>
    </section>
  );
}

/** Only the next step, where there is no room beside the conversation. */
export function NextStep({ step, ...actions }: { step: Step } & StepActions) {
  return (
    <div className="next-step">
      <p>
        <span className="faint">{setup.next}: </span>
        <strong>{setup.steps[step.name].title}</strong>
      </p>
      <StepButton step={step} {...actions} />
    </div>
  );
}

function StepButton({
  step: { name, playbookId = "" },
  onDescribe,
  onAddPeople,
  onLaunch,
}: { step: Step } & StepActions) {
  const { action } = setup.steps[name];
  switch (name) {
    case "describe":
      return (
        <Button size="small" onClick={onDescribe}>
          {action}
        </Button>
      );
    case "people":
      return (
        <Button size="small" onClick={onAddPeople}>
          {action}
        </Button>
      );
    case "launch":
      return (
        <Button size="small" onClick={onLaunch}>
          {action}
        </Button>
      );
    case "test":
      return (
        <Link className="button quiet small-button" href={`/calls/new?playbook=${playbookId}`}>
          {action}
        </Link>
      );
    case "publish":
    case "answer":
      return (
        <Link
          className="button quiet small-button"
          href={href("/playbooks/:id", { id: playbookId })}
        >
          {action}
        </Link>
      );
  }
}
