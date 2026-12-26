import { urlOf } from "../../api/client.ts";
import { addressOf } from "../../components/period.ts";
import { todayInIndia } from "../../format.ts";
import { dayFrom } from "../../json.ts";

/** Where a link to the former page about one day leads now, with its day and its playbook. */
export function addressOfDay(search: string, today = todayInIndia()): string {
  const old = new URLSearchParams(search);
  const day = dayFrom(old.get("date") ?? "");
  const isEarlier = day !== null && day < today;
  const { period, from, to } = addressOf(isEarlier ? { first: day, last: day } : "today");
  const query = { period, from, to, playbook: old.get("playbook") ?? "" };
  const given = Object.entries(query).filter(([, value]) => value);
  return urlOf("/dashboard", { query: Object.fromEntries(given) });
}
