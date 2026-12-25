import { ApiError } from "../../api/errors.ts";
import { strings } from "../../strings/index.ts";

/** The server counts questions from 0 and this form from 1, so its answer would name the wrong one. */
export function withQuestionNumbers(error: Error | null): Error | null {
  if (!(error instanceof ApiError)) return error;
  const message = error.message.replace(
    /\bspec\.fields\.(\d+)(?:\.(?:text|number|choice|date|line_items)\b)?/g,
    (_, index: string) => strings.playbooks.question(Number(index) + 1),
  );
  return new ApiError(error.code, error.status, message, error.requestId);
}
