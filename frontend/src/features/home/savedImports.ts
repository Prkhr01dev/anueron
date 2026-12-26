import { isJsonObject, type Json, type JsonObject } from "../../json.ts";
import { remember, remembered } from "../../remembered.ts";
import type { FileKind } from "./assistant.ts";

/** What a person saved from a file in a chat. */
export interface SavedImport {
  kind: FileKind;
  rows: number;
  leftOut: number;
}

const NAME = "imports";
/** The oldest go first. Nobody scrolls back to them. */
const MOST = 50;

/**
 * By the reply that asked for the file. The server does not know which reply an import belongs to,
 * so this browser keeps it. Only the numbers: a file's name or its rows can name people.
 */
export function rememberImport(replyId: string, { kind, rows, leftOut }: SavedImport): void {
  const others = Object.entries(all()).filter(([id]) => id !== replyId);
  const kept = [...others, [replyId, { kind, rows, leftOut }]].slice(-MOST);
  remember(NAME, JSON.stringify(Object.fromEntries(kept)));
}

export function savedImport(replyId: string): SavedImport | null {
  const { kind, rows, leftOut } = objectOr(all()[replyId]);
  if (kind !== "contacts" && kind !== "products") return null;
  if (typeof rows !== "number" || typeof leftOut !== "number") return null;
  return { kind, rows, leftOut };
}

function all(): JsonObject {
  try {
    return objectOr(JSON.parse(remembered(NAME) ?? "{}") as Json);
  } catch {
    // Somebody else changed it. The cards then ask for the file, as without it.
    return {};
  }
}

function objectOr(value: Json | undefined): JsonObject {
  return value !== undefined && isJsonObject(value) ? value : {};
}
