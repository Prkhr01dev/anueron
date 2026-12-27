import { strings } from "../../strings/index.ts";

const { playbooks } = strings;

export const ABOUT_ID = "part-about";
export const WORDS_ID = "part-words";
export const QUESTIONS_ID = "part-questions";
export const ACTIONS_ID = "part-actions";

/** The parts of the form, from top to bottom. */
export const PARTS = [
  { id: ABOUT_ID, title: playbooks.about },
  { id: WORDS_ID, title: playbooks.words },
  { id: QUESTIONS_ID, title: playbooks.questions },
  { id: ACTIONS_ID, title: playbooks.actions },
] as const;
