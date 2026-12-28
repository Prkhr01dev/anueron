import { useQuery } from "@tanstack/react-query";
import { urlOf, type Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { Icon, type IconName } from "../../components/Icon.tsx";
import { dayName } from "../../components/period.ts";
import { Row, RowBones, RowList } from "../../components/Row.tsx";
import { Avatar } from "../../components/ui/Avatar.tsx";
import { formatTime, todayInIndia } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { timeOf } from "../approvals/days.ts";
import { summaryOf } from "../approvals/summary.ts";
import { RequestTag } from "../calls/CameOfIt.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { Panel, Part } from "./Block.tsx";
import { needsOf, type NeedName } from "./figures.ts";
import { attentionQuery, newestWaitingQuery } from "./queries.ts";

type Attention = Schemas["Attention"];
type Need = ReturnType<typeof needsOf>[number];

const { needs } = strings.dashboard;

const ICONS: Record<NeedName, IconName> = {
  requests: "approvals",
  late_orders: "orders",
  orders_due_today: "orders",
  value_calls: "calls",
  unread_calls: "calls",
  message_problems: "message",
  empty_products: "products",
  running_out: "products",
  unknown_calls: "calls",
};

/** Always about now, whatever days the page shows. */
export function NeedsYou() {
  const query = useQuery(attentionQuery());
  const newest = useQuery(newestWaitingQuery);
  const waiting = query.data?.requests ?? { count: 0, oldest_at: null };
  const shown = newest.data?.items.length ?? 0;
  return (
    <Panel
      title={needs.title}
      note={waiting.count > 0 && needs.waiting(waiting.count, firstDay(waiting.oldest_at))}
      query={query}
      loading={<RowBones />}
      foot={
        waiting.count > 0 && (
          <>
            <span>{shown > 0 && waiting.count > shown && needs.newest(shown, waiting.count)}</span>
            <Link className="button dark" href="/approvals">
              {needs.openApprovals}
            </Link>
          </>
        )
      }
    >
      {(attention) => {
        const items = needsOf(attention);
        const others = items.filter(({ name }) => name !== "requests");
        if (items.length === 0) {
          return (
            <p className="nothing-waits">
              <Icon name="check" />
              {needs.none}
            </p>
          );
        }
        return (
          <>
            {waiting.count > 0 && (
              <Part name={needs.requests} query={newest} loading={<RowBones />}>
                {({ items }) => (
                  <RowList label={needs.requests}>
                    {items.map((request) => (
                      <Request key={request.id} request={request} />
                    ))}
                  </RowList>
                )}
              </Part>
            )}
            {others.length > 0 && <Others needs={others} attention={attention} />}
          </>
        );
      }}
    </Panel>
  );
}

function firstDay(iso: string | null): string | null {
  return iso && dayName(todayInIndia(new Date(iso)));
}

function Request({ request }: { request: Schemas["ProposalSummary"] }) {
  const { id, contact_name } = request;
  const at = timeOf(request);
  return (
    <Row
      mark={<Avatar name={contact_name} size="row" />}
      title={contact_name}
      sub={<PlainText text={summaryOf(request)} />}
      href={href("/approvals/:id", { id })}
      end={
        <>
          <RequestTag {...request} />
          <time dateTime={at}>
            {dayName(todayInIndia(new Date(at)))}, {formatTime(at)}
          </time>
        </>
      }
    />
  );
}

function Others({ needs: others, attention }: { needs: readonly Need[]; attention: Attention }) {
  return (
    <ul className="other-needs">
      {others.map(({ name, count }) => (
        <li key={name}>
          <Link href={needHref(name, attention)}>
            <Icon name={ICONS[name]} />
            <span>
              <strong>{count}</strong> {needs.items[name](count)}
            </span>
            <Icon name="right" look="small" />
          </Link>
        </li>
      ))}
    </ul>
  );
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
