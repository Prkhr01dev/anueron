import { useQuery } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { urlOf } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { Icon } from "../../components/Icon.tsx";
import { formatDayTime, formatTime, todayInIndia } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { Part } from "./Block.tsx";
import { needsOf, type NeedName } from "./figures.ts";
import { attentionQuery } from "./queries.ts";

type Attention = Schemas["Attention"];

const { needs } = strings.dashboard;
const PRESSING: ReadonlySet<NeedName> = new Set(["late_orders", "running_out", "empty_products"]);
const OLD_MS = 24 * 3_600_000;

/** Section 1. Always about now, whatever the period below it is. */
export function NeedsYou() {
  const query = useQuery(attentionQuery());
  return (
    <section className="needs-now" aria-label={needs.title}>
      <Part name={needs.title} query={query} lines={2}>
        {(attention) => {
          const items = needsOf(attention);
          if (items.length === 0) {
            return (
              <p className="needs-none">
                <Icon name="check" />
                {needs.none}
              </p>
            );
          }
          return (
            <ul>
              {items.map(({ name, count }) => (
                <li key={name}>
                  <Link href={needHref(name, attention)}>
                    <strong>{count}</strong>
                    <span className="needs-what">{needs.items[name](count)}</span>
                    <span
                      className={isPressing(name, attention) ? "small pressing" : "muted small"}
                    >
                      {noteOf(name, attention)}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          );
        }}
      </Part>
    </section>
  );
}

function isPressing(name: NeedName, { requests }: Attention): boolean {
  if (name !== "requests") return PRESSING.has(name);
  return requests.oldest_at !== null && Date.now() - Date.parse(requests.oldest_at) > OLD_MS;
}

function noteOf(name: NeedName, { requests, running_out }: Attention): string | null {
  if (name === "requests") return requests.oldest_at && needs.since(shortTime(requests.oldest_at));
  if (name === "running_out") {
    const [first] = running_out;
    return first ? needs.runsOut(first.name, first.days_left) : null;
  }
  return needs.notes[name];
}

function shortTime(iso: string): string {
  return todayInIndia(new Date(iso)) === todayInIndia() ? formatTime(iso) : formatDayTime(iso);
}

/** The list that has exactly what is counted. */
export function needHref(name: NeedName, { running_out }: Attention): string {
  switch (name) {
    case "requests":
      return "/approvals";
    case "late_orders":
      return "/orders?show=late";
    case "orders_due_today":
      return "/orders?show=today";
    case "value_calls":
      return urlOf("/calls", { query: { needs: "value_check" } });
    case "unread_calls":
      return urlOf("/calls", { query: { needs: "reading" } });
    case "unknown_calls":
      return urlOf("/calls", { query: { state: "dial_unknown" } });
    case "message_problems":
      return urlOf("/approvals", { query: { status: "all", message: "problem" } });
    case "empty_products":
      return urlOf("/products", { query: { stock: "out" } });
    case "running_out":
      return urlOf("/products", { query: { ids: running_out.map(({ id }) => id).join(",") } });
  }
}
