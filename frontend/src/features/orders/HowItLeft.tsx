import type { Schemas } from "../../api/client.ts";
import { Button } from "../../components/Button.tsx";
import { Facts } from "../../components/Facts.tsx";
import { PlainText } from "../../components/PlainText.tsx";
import { CardPart } from "../../components/Section.tsx";
import { formatDayTime } from "../../format.ts";
import { strings } from "../../strings/index.ts";

const { left: words } = strings.orders;

interface HowItLeftProps {
  dispatch: Schemas["DispatchDetail"] | null;
  onChange: () => void;
}

/** Vehicle, driver and who sent it. An older order may have none of it. */
export function HowItLeft({ dispatch, onChange }: HowItLeftProps) {
  const shown = (text: string | null | undefined) => (text ? <PlainText text={text} /> : null);
  return (
    <CardPart title={words.title}>
      {dispatch === null && <p>{words.nobodyNoted}</p>}
      {dispatch?.way === "collected" && <p>{words.collected}</p>}
      {dispatch && (
        <Facts
          facts={{
            [words.vehicle]: shown(dispatch.vehicle),
            [words.number]: shown(dispatch.vehicle_number),
            [words.driver]: shown(dispatch.driver),
            [words.supervisor]: shown(dispatch.supervisor),
          }}
        />
      )}
      <div className="actions">
        {dispatch && (
          <span className="muted small">
            <PlainText text={words.saved(dispatch.set_by, formatDayTime(dispatch.created_at))} />
          </span>
        )}
        <Button size="small" onClick={onChange}>
          {dispatch ? words.change : words.add}
        </Button>
      </div>
    </CardPart>
  );
}
