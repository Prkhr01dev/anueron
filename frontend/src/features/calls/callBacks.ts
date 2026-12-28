import type { Schemas } from "../../api/client.ts";

type Call = Pick<Schemas["CallSummary"], "id" | "contact_name" | "manager_answered">;

/** The calls of people who asked for the manager and got nobody, each person once with the first. */
export function callersToCallBack<Row extends Call>(calls: readonly Row[]): Row[] {
  const named = new Set<string>();
  return calls.filter(({ manager_answered, contact_name }) => {
    if (manager_answered !== false || named.has(contact_name)) return false;
    named.add(contact_name);
    return true;
  });
}
