import type { Schemas } from "../../api/client.ts";

export type Spec = Schemas["PlaybookSpec"];
export type Question = Spec["fields"][number];
type Language = Schemas["Language"];

/** The limits of every answer type, as typed. A question uses only those of its own type. */
export interface Limits {
  maxLength: string;
  min: string;
  max: string;
  /** One option on each line. */
  options: string;
  withinDays: string;
  maxItems: string;
  maxQuantity: string;
}

export interface QuestionDraft {
  /** Stays the same when the key is edited, so an action never loses its question. */
  id: number;
  key: string;
  ask: string;
  required: boolean;
  type: Question["type"];
  limits: Limits;
}

export interface ActionDraft {
  use: string;
  questionId: number;
  approve: Schemas["StaffRole"];
}

/** A playbook as its form holds it. */
export interface Draft {
  name: string;
  businessName: string;
  direction: Spec["direction"];
  goal: string;
  languages: Language[];
  opening: string;
  /** One reason on each line. */
  handOverWhen: string;
  questions: QuestionDraft[];
  actions: ActionDraft[];
  notify: Schemas["NotifyRule"][];
}

/** The same defaults as `backend/app/playbooks/spec.py`, for a question that is new. */
const NEW_LIMITS: Limits = {
  maxLength: "500",
  min: "",
  max: "",
  options: "",
  withinDays: "90",
  maxItems: "20",
  maxQuantity: "1000",
};

export function draftFrom(spec: Spec): Draft {
  const questions = spec.fields.map((question, id) => questionDraft(question, id));
  return {
    name: spec.name,
    businessName: spec.business_name,
    direction: spec.direction,
    goal: spec.goal,
    languages: spec.languages,
    opening: spec.opening,
    handOverWhen: spec.hand_over_when.join("\n"),
    questions,
    actions: (spec.actions ?? []).map(({ use, from, approve }) => ({
      use,
      questionId: questions.findIndex((question) => question.key === from),
      approve,
    })),
    notify: spec.notify ?? [],
  };
}

/** Whether leaving would lose anything. Typing something and putting it back is no change. */
export function isChanged(draft: Draft, spec: Spec): boolean {
  return JSON.stringify(draft) !== JSON.stringify(draftFrom(spec));
}

/** `key` names the playbook and can never change. */
export function specFrom(key: string, draft: Draft): Schemas["PlaybookSpec"] {
  const keys = new Map(draft.questions.map((question) => [question.id, question.key]));
  return {
    key,
    name: draft.name,
    business_name: draft.businessName,
    direction: draft.direction,
    goal: draft.goal,
    languages: draft.languages,
    opening: draft.opening,
    hand_over_when: lines(draft.handOverWhen),
    fields: draft.questions.map(questionFrom),
    actions: draft.actions.map(({ use, questionId, approve }) => ({
      use,
      from: keys.get(questionId) ?? "",
      approve,
    })),
    notify: draft.notify,
  };
}

export function withNewQuestion(questions: QuestionDraft[]): QuestionDraft[] {
  const id = Math.max(-1, ...questions.map((question) => question.id)) + 1;
  const added = {
    id,
    key: "",
    ask: "",
    required: false,
    type: "text",
    limits: NEW_LIMITS,
  } as const;
  return [...questions, added];
}

function questionDraft(question: Question, id: number): QuestionDraft {
  const { key, ask, required, type } = question;
  return { id, key, ask, required, type, limits: { ...NEW_LIMITS, ...limitsOf(question) } };
}

function limitsOf(question: Question): Partial<Limits> {
  switch (question.type) {
    case "text":
      return { maxLength: String(question.max_length) };
    case "number":
      return { min: String(question.min), max: String(question.max) };
    case "choice":
      return { options: question.options.join("\n") };
    case "date":
      return { withinDays: String(question.within_days) };
    case "line_items":
      return { maxItems: String(question.max_items), maxQuantity: String(question.max_quantity) };
    case "address":
      return {};
  }
}

function questionFrom({ key, ask, required, type, limits }: QuestionDraft): Question {
  const base = { key, ask, required };
  switch (type) {
    case "text":
      return { ...base, type, max_length: numberFrom(limits.maxLength) };
    case "number":
      return { ...base, type, min: numberFrom(limits.min), max: numberFrom(limits.max) };
    case "choice":
      return { ...base, type, options: lines(limits.options) };
    case "date":
      return { ...base, type, within_days: numberFrom(limits.withinDays) };
    case "line_items":
      return {
        ...base,
        type,
        max_items: numberFrom(limits.maxItems),
        max_quantity: numberFrom(limits.maxQuantity),
      };
    case "address":
      return { ...base, type };
  }
}

/** A blank is not zero. NaN is sent as null, which the server refuses with a reason. */
function numberFrom(text: string): number {
  return text.trim() === "" ? NaN : Number(text);
}

function lines(text: string): string[] {
  return text
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
}
