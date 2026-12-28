import type { Schemas } from "../../api/client.ts";

type Playbook = Pick<Schemas["PlaybookSummary"], "id" | "published_version" | "has_draft"> & {
  spec: Pick<Schemas["PlaybookSpec"], "direction"> | null;
};

/** What a business has done so far, all of it read from saved records. */
export interface Progress {
  playbooks: readonly Playbook[];
  hasContacts: boolean;
  hasTested: boolean;
  /** Any call that was more than a test. */
  hasLaunched: boolean;
}

export type StepName = "describe" | "publish" | "people" | "test" | "launch" | "answer";

export interface Step {
  name: StepName;
  isDone: boolean;
  /** The playbook that the step is about. */
  playbookId?: string;
}

/** From nothing to a launched job. Which steps there are depends on who calls whom. */
export function stepsFrom({ playbooks, hasContacts, hasTested, hasLaunched }: Progress): Step[] {
  const published = playbooks.find(({ published_version }) => published_version !== null);
  const [newest] = playbooks;
  const about = published ?? newest;
  const playbook = about ? { playbookId: about.id } : {};
  // Without a published playbook nobody knows yet. Most jobs call people, so that is the default.
  const onlyAnswers =
    published !== undefined &&
    playbooks.every(
      ({ published_version, spec }) => published_version === null || spec?.direction === "inbound",
    );
  return [
    {
      name: newest && !published ? "publish" : "describe",
      isDone: published !== undefined,
      ...playbook,
    },
    ...(onlyAnswers ? [] : [{ name: "people" as const, isDone: hasContacts }]),
    { name: "test", isDone: hasTested, ...playbook },
    { name: onlyAnswers ? "answer" : "launch", isDone: hasLaunched, ...playbook },
  ];
}

/** What to do now. Undefined once real calls were made, whatever was left out on the way there. */
export function nextStep(steps: readonly Step[]): Step | undefined {
  if (steps.at(-1)?.isDone) return undefined;
  return steps.find(({ isDone }) => !isDone);
}
