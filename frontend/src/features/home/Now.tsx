import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { api, urlOf, type Schemas } from "../../api/client.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { daysOf } from "../../components/period.ts";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Row, RowList } from "../../components/Row.tsx";
import { Avatar } from "../../components/ui/Avatar.tsx";
import { formatAmount } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { openCountQuery, PROPOSALS_KEY } from "../approvals/queries.ts";
import { needHref } from "../dashboard/NeedsYou.tsx";
import { needsOf } from "../dashboard/figures.ts";
import { attentionQuery, callFiguresQuery, callsQuery, listOf } from "../dashboard/queries.ts";
import { openOrdersQuery, ORDERS_KEY } from "../orders/queries.ts";
import { RequestList } from "./Requests.tsx";

const { now } = strings.home;
const SHOWN = 4;

/** What a person would want to know before asking. Each part loads on its own. */
export function Now({ guide }: { guide: ReactNode }) {
  const { data: open } = useQuery(openCountQuery);
  // The first steps come first until there is work that waits.
  const isWaiting = open !== undefined && open.count > 0;
  return (
    <>
      {!isWaiting && guide}
      <Waiting />
      <CallBacks />
      <OpenOrders />
      {isWaiting && guide}
      <Today />
      <RunningOut />
    </>
  );
}

/** The same in a few lines, where there is no room for it beside the conversation. */
export function Glance() {
  const { data } = useQuery(attentionQuery());
  const items = data ? needsOf(data) : [];
  if (!data || items.length === 0) return null;
  return (
    <section className="glance">
      <h2>{strings.dashboard.needs.title}</h2>
      <ul className="now-figures">
        {items.map(({ name, count }) => (
          <Figure key={name} count={count} href={needHref(name, data)}>
            {strings.dashboard.needs.items[name](count)}
          </Figure>
        ))}
      </ul>
    </section>
  );
}

function Waiting() {
  const { data: open } = useQuery(openCountQuery);
  const query = useQuery({
    queryKey: [...PROPOSALS_KEY, "newest", SHOWN],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/proposals", { query: { is_open: true, limit: SHOWN }, signal }),
  });
  const count = open?.count ?? query.data?.items.length ?? 0;
  return (
    <section>
      <Head
        title={count === 0 && query.data ? now.nothingWaits : now.waiting(count)}
        link={count > 0 && <Link href="/approvals">{now.openAll}</Link>}
      />
      <QueryView query={query}>{({ items }) => <RequestList requests={items} />}</QueryView>
    </section>
  );
}

const MOST_CALL_BACKS = 2;

/** Whoever asked for the manager in the last days and reached nobody. Left out while there is none. */
function CallBacks() {
  const { data } = useQuery(callsQuery({ days: daysOf("7d"), playbook: null, direction: null }));
  const missed = data?.items.filter(({ manager_answered }) => manager_answered === false) ?? [];
  if (missed.length === 0) return null;
  return (
    <section>
      <Head title={now.callBacks} />
      <RowList>
        {missed.slice(0, MOST_CALL_BACKS).map((call) => (
          <Row
            key={call.id}
            mark={<Avatar name={call.contact_name} size="row" />}
            title={call.contact_name}
            sub={strings.dashboard.people.wantedManager}
            href={href("/calls/:id", { id: call.id })}
          />
        ))}
      </RowList>
    </section>
  );
}

/** Left out while no order is open. */
function OpenOrders() {
  const { data } = useQuery(openOrdersQuery);
  if (!data || data.to_prepare + data.ready === 0) return null;
  const { late, due_today, to_prepare, ready } = data;
  const figures = [
    ["late", late, now.lateOrders],
    ["today", due_today, now.dueToday],
    ["to_prepare", to_prepare, now.toPrepare],
    ["ready", ready, now.readyOrders],
  ] as const;
  return (
    <section>
      <Head title={now.orders} link={<Link href="/orders">{now.openOrders}</Link>} />
      <ul className="now-figures">
        {figures.map(
          ([show, count, label]) =>
            count > 0 && (
              <Figure key={show} count={count} href={urlOf("/orders", { query: { show } })}>
                {label}
              </Figure>
            ),
        )}
      </ul>
      <FirstOrders stage={to_prepare > 0 ? "to_prepare" : "ready"} />
    </section>
  );
}

const ORDERS_SHOWN = 2;

/** Whose orders come first, in the order of the page with all of them. */
function FirstOrders({ stage }: { stage: Schemas["OrderStage"] }) {
  const { data } = useQuery({
    queryKey: [...ORDERS_KEY, "first", stage, ORDERS_SHOWN],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/orders", { query: { stage, limit: ORDERS_SHOWN }, signal }),
  });
  return (
    <RowList>
      {data?.items.map(({ id, contact_name, lines }) => (
        <Row
          key={id}
          mark={<Avatar name={contact_name} size="row" />}
          title={contact_name}
          sub={
            <PlainText
              text={lines
                .map(({ product_name, quantity, unit }) =>
                  [product_name, formatAmount(quantity, unit)].join(", "),
                )
                .join("; ")}
            />
          }
          href={href("/orders/:id", { id })}
        />
      ))}
    </RowList>
  );
}

function Today() {
  const scope = { days: daysOf("today"), playbook: null, direction: null };
  const query = useQuery(callFiguresQuery(scope));
  return (
    <section>
      <Head title={now.today} link={<Link href="/dashboard?period=today">{now.dashboard}</Link>} />
      <QueryView query={query}>
        {({ path, days }) => {
          const missed = days.reduce((sum, { not_reached }) => sum + not_reached, 0);
          if (path.calls === 0) return <p className="muted">{now.noCalls}</p>;
          return (
            <ul className="now-figures">
              <Figure
                count={path.completed}
                href={listOf("/calls", scope, { outcome: "completed" })}
              >
                {now.completed(path.calls)}
              </Figure>
              {missed > 0 && (
                <Figure count={missed} href={listOf("/calls", scope, { outcome: "not_reached" })}>
                  {now.notReached}
                </Figure>
              )}
            </ul>
          );
        }}
      </QueryView>
    </section>
  );
}

/** Left out while nothing runs out. The dashboard says when this cannot be read. */
function RunningOut() {
  const { data } = useQuery(attentionQuery());
  if (!data || (data.empty_products === 0 && data.running_out.length === 0)) return null;
  return (
    <section>
      <Head title={now.runningOut} link={<Link href="/products">{now.stock}</Link>} />
      <ul className="now-figures">
        {data.empty_products > 0 && (
          <Figure
            count={data.empty_products}
            href={urlOf("/products", { query: { stock: "out" } })}
          >
            {now.emptyProducts(data.empty_products)}
          </Figure>
        )}
        {data.running_out.map(({ id, name, available, days_left }) => (
          <Figure key={id} count={available} href={urlOf("/products", { query: { ids: id } })}>
            {name}
            <span className="muted">, {now.daysLeft(days_left)}</span>
          </Figure>
        ))}
      </ul>
    </section>
  );
}

function Head({ title, link }: { title: string; link?: ReactNode }) {
  return (
    <div className="now-head">
      <h2>{title}</h2>
      {link}
    </div>
  );
}

function Figure({ count, href, children }: { count: number; href: string; children: ReactNode }) {
  return (
    <li>
      <Link href={href}>
        <strong>{count}</strong>
        <span>{children}</span>
      </Link>
    </li>
  );
}
