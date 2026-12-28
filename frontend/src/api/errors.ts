import { strings } from "../strings/index.ts";
import { problemsIn, withFieldNames } from "./fieldNames.ts";

/** Codes the server sends are listed in `backend/app/core/errors.py`. These two are ours. */
export const NO_ANSWER = "no_answer";
export const UNREADABLE = "unreadable";
/** The server's own word that a service it needs cannot help, and that nothing was saved. */
const UNAVAILABLE = "unavailable";
const INVALID_INPUT = "invalid_input";

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;
  readonly requestId: string | undefined;
  /** What is wrong with each field, by its path. Empty unless the input was refused. */
  readonly problems: ReadonlyMap<string, string>;

  constructor(
    code: string,
    status: number,
    message: string,
    requestId?: string,
    problems: ReadonlyMap<string, string> = new Map(),
  ) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.requestId = requestId;
    this.problems = problems;
  }
}

/** A change may or may not have reached the server, so the message must not assume either. */
export function noAnswer(isChange: boolean): ApiError {
  const { changeUnknown, noAnswer } = strings.errors;
  return new ApiError(NO_ANSWER, 0, isChange ? changeUnknown : noAnswer);
}

/** Only a refusal (4xx), or our own server saying so, means for certain that nothing was saved. */
export function errorFrom(status: number, body: unknown, isChange: boolean): ApiError {
  const { changeUnknown, unreadable } = strings.errors;
  const mayBeSaved = isChange && !isRefusal(status);
  if (isErrorBody(body)) {
    const { code, message, request_id } = body.error;
    if (code === INVALID_INPUT) {
      return new ApiError(code, status, withFieldNames(message), request_id, problemsIn(message));
    }
    const isUnknown = mayBeSaved && code !== UNAVAILABLE;
    return new ApiError(code, status, isUnknown ? changeUnknown : message, request_id);
  }
  return new ApiError(UNREADABLE, status, mayBeSaved ? changeUnknown : unreadable);
}

/** For the error of a change: it may or may not have been saved, so it must not be sent again unseen. */
export function isOutcomeUnknown(error: unknown): boolean {
  return error instanceof ApiError && error.code !== UNAVAILABLE && !isRefusal(error.status);
}

function isRefusal(status: number): boolean {
  return status >= 400 && status < 500;
}

/** Of the last request, by field. */
export function problemsOf(error: Error | null): ReadonlyMap<string, string> {
  return error instanceof ApiError ? error.problems : new Map();
}

export function isApiError(error: unknown, code: string): boolean {
  return error instanceof ApiError && error.code === code;
}

export function isSignedOut(error: unknown): boolean {
  return error instanceof ApiError && error.status === 401;
}

/** The address asks for something that is not there, or could never be. */
export function isMissing(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 404 || error.status === 422);
}

/** Asking again can only help when the server failed or did not answer. */
export function isWorthRetrying(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 0 || error.status >= 500);
}

interface ErrorBody {
  error: { code: string; message: string; request_id: string };
}

function isErrorBody(body: unknown): body is ErrorBody {
  if (!isObject(body) || !isObject(body.error)) return false;
  const { code, message, request_id } = body.error;
  return [code, message, request_id].every((part) => typeof part === "string");
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}
