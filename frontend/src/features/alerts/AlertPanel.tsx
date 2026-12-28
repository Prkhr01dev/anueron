import type { ComponentProps } from "react";
import type { Schemas } from "../../api/client.ts";
import { moveFocus } from "../../app/announce.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { Drawer } from "../../components/Drawer.tsx";
import { EmptyState } from "../../components/EmptyState.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Row, RowList } from "../../components/Row.tsx";
import { Avatar } from "../../components/ui/Avatar.tsx";
import { formatDayTime, formatTime, todayInIndia } from "../../format.ts";
import { strings } from "../../strings/index.ts";
import { mayDecide } from "../approvals/bulk.ts";
import { REQUEST_ID } from "../approvals/queries.ts";
import { summaryOf } from "../approvals/summary.ts";
import { RequestTag } from "../calls/CameOfIt.tsx";
import type { useDeviceAlerts } from "./deviceAlerts.ts";
import { countNew, unseenOf, type Seen } from "./seen.ts";
import { groupAlerts } from "./words.ts";

const { alerts, approvals } = strings;
type Request = Schemas["ProposalSummary"];
type Device = ReturnType<typeof useDeviceAlerts>;

interface AlertPanelProps {
  query: ComponentProps<typeof QueryView<Schemas["Page_ProposalSummary_"]>>["query"];
  /** What the person had seen before it opened. */
  seen: Seen;
  device: Device;
  onClose: () => void;
}

export function AlertPanel({ query, seen, device, onClose }: AlertPanelProps) {
  const count = query.data ? countNew(query.data, seen) : "";
  const title = (
    <>
      {alerts.title} {count && <span className="alert-count">{alerts.countNew(count)}</span>}
    </>
  );
  return (
    <Drawer title={title} onClose={onClose}>
      <div className="stack">
        <QueryView query={query}>
          {({ items }) =>
            items.length === 0 ? (
              <EmptyState icon="bell" text={alerts.empty} />
            ) : (
              <div
                onClick={({ defaultPrevented }) => {
                  // Only a link that was followed here prevents what the browser would do.
                  if (!defaultPrevented) return;
                  onClose();
                  moveFocus(REQUEST_ID);
                }}
              >
                {groupAlerts(items, todayInIndia()).map(({ title, rows, isOneDay }) => (
                  <section key={title} className="alert-list">
                    <h3>{title}</h3>
                    <RowList label={title}>
                      {rows.map((request) => (
                        <Alert
                          key={request.id}
                          request={request}
                          isNew={unseenOf([request], seen).length > 0}
                          isOneDay={isOneDay}
                        />
                      ))}
                    </RowList>
                  </section>
                ))}
                <Link className="text-link" href="/approvals">
                  {alerts.openAll}
                </Link>
              </div>
            )
          }
        </QueryView>
        <DeviceAlerts {...device} />
      </div>
    </Drawer>
  );
}

interface AlertProps {
  request: Request;
  isNew: boolean;
  isOneDay: boolean;
}

function Alert({ request, isNew, isOneDay }: AlertProps) {
  const { role } = useUser();
  const { id, contact_name, created_at } = request;
  return (
    <Row
      mark={<Avatar name={contact_name} size="row" />}
      title={contact_name}
      href={href("/approvals/:id", { id })}
      sub={
        <>
          <PlainText text={summaryOf(request)} />
          {!mayDecide(role, request) && <span className="block">{approvals.ownerOnly}</span>}
        </>
      }
      end={
        <>
          <RequestTag {...request} />
          <span className="alert-when">
            {isNew && <span className="new">{alerts.isNew}</span>}
            <time dateTime={created_at}>
              {isOneDay ? formatTime(created_at) : formatDayTime(created_at)}
            </time>
          </span>
        </>
      }
    />
  );
}

function DeviceAlerts({ state, turnOn, turnOff }: Device) {
  const { device } = alerts;
  return (
    <section className="device-alerts">
      <div>
        <h3>{device.title}</h3>
        <p className="muted small" role="status">
          {device[state]}
        </p>
      </div>
      {state === "off" && <Button onClick={() => void turnOn()}>{device.turnOn}</Button>}
      {state === "on" && <Button onClick={turnOff}>{device.turnOff}</Button>}
    </section>
  );
}
