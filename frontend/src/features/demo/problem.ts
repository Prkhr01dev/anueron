import { ApiError, isMissing, isSignedOut } from "../../api/errors.ts";
import { strings } from "../../strings/index.ts";

const { demo } = strings;
const NO_LINK = "no_link";
const TOO_MANY = 429;

/**
 * Without the private link the server answers 401, as it does to a person who is signed out. The
 * rest of the app would then sign out a team member who only looked at the demo, so here it gets a
 * code of its own.
 */
export function forVisitor(error: unknown): unknown {
  if (!isSignedOut(error)) return error;
  return new ApiError(NO_LINK, 403, `${demo.private.title}. ${demo.private.text}`);
}

/** Why a clip was not played, in words for a visitor. */
export function clipProblem(error: unknown): unknown {
  if (!isBusy(error)) return forVisitor(error);
  return new ApiError(error.code, error.status, demo.clipsBusy);
}

/** A key that the server cannot even read is as wrong as one that it does not know. */
export function visitProblem(error: unknown): unknown {
  const isUnreadable = error instanceof ApiError && error.status === 422;
  return forVisitor(isUnreadable ? new ApiError(error.code, 401, error.message) : error);
}

export function needsLink(error: unknown): boolean {
  return error instanceof ApiError && error.code === NO_LINK;
}

export function isBusy(error: unknown): error is ApiError {
  return error instanceof ApiError && error.status === TOO_MANY;
}

/** What stands in place of all calls: there is nothing to choose from. */
export function wholePage(error: unknown): { icon: "lock"; title: string; text: string } | null {
  if (needsLink(error)) return { icon: "lock", ...demo.private };
  return isMissing(error) ? { icon: "lock", ...demo.closed } : null;
}
