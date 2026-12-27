import { fieldNames, inQuestion, onLine } from "../strings/fieldNames.ts";

/** The server starts each reason with the field's path, such as `spec.fields.0.choice.options: `. */
const PATH = /(^|; )(\w+(?:\.\w+)*): /g;
const QUESTION =
  /^fields\.(\d+)(?:\.(?:text|number|choice|date|line_items|address)(?=\.|$))?(?:\.(.+))?$/;

/** The reasons in a refusal, by the path of their field. */
export function problemsIn(message: string): ReadonlyMap<string, string> {
  const starts = [...message.matchAll(PATH)];
  return new Map(
    starts.map(({ index, 0: start, 2: path = "" }, at) => [
      withoutSpec(path),
      message.slice(index + start.length, starts[at + 1]?.index),
    ]),
  );
}

/** The refusal with each field called as it is on the page. */
export function withFieldNames(message: string): string {
  return message.replace(
    PATH,
    (_, start: string, path: string) => `${start}${nameOf(withoutSpec(path)) ?? path}: `,
  );
}

/** What is wrong with one field, or with one of the lines in it. For beside the field. */
export function problemOf(
  problems: ReadonlyMap<string, string>,
  field: string,
): string | undefined {
  for (const [path, reason] of problems) {
    if (path === field) return sentence(reason);
    const line = /^\.(\d+)$/.exec(path.startsWith(field) ? path.slice(field.length) : "")?.[1];
    if (line) return `${onLine(Number(line) + 1)}: ${reason}.`;
  }
}

/** A playbook's draft is sent inside another object. The person sees only the playbook. */
function withoutSpec(path: string): string {
  return path
    .replace(/^spec\./, "")
    .replace(QUESTION, "fields.$1.$2")
    .replace(/\.$/, "");
}

function nameOf(path: string): string | undefined {
  const [, question, part] = QUESTION.exec(path) ?? [];
  // The server counts from 0, and the page from 1.
  if (question) {
    const name = part && nameOf(part);
    return [inQuestion(Number(question) + 1), name ?? part].filter(Boolean).join(", ");
  }
  const [, field = path, line] = /^(\w+)\.(\d+)$/.exec(path) ?? [];
  const name = Object.hasOwn(fieldNames, field) ? fieldNames[field] : undefined;
  return name && line ? `${name}, ${onLine(Number(line) + 1).toLowerCase()}` : name;
}

function sentence(reason: string): string {
  return `${reason.charAt(0).toUpperCase()}${reason.slice(1)}.`;
}
