import { useQuery } from "@tanstack/react-query";
import { useSearchParam } from "../../app/router.tsx";
import { TextField } from "../../components/Field.tsx";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Section } from "../../components/Section.tsx";
import { Tag } from "../../components/Tag.tsx";
import { formatDate, formatDateTime } from "../../format.ts";
import { dayFrom, isDay } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { PlaybookFilter } from "../playbooks/PlaybookFilter.tsx";
import { CallCounts } from "./CallCounts.tsx";
import { Findings } from "./Findings.tsx";
import { summaryQuery, type Summary } from "./queries.ts";
import { WaitingList } from "./WaitingList.tsx";

const { today } = strings;

export function TodayPage() {
  const [dateParam, setDate] = useSearchParam("date");
  const [playbook, setPlaybook] = useSearchParam("playbook");
  const query = useQuery(summaryQuery(dayFrom(dateParam), playbook || null));
  return (
    <Page title={today.title}>
      <div className="filters">
        <TextField
          label={today.day}
          hint={today.dayHint}
          type="date"
          value={isDay(dateParam) ? dateParam : (query.data?.date ?? "")}
          onChange={setDate}
        />
        <PlaybookFilter value={playbook} onChange={setPlaybook} />
      </div>
      <QueryView query={query}>
        {(summary) => <SummaryView summary={summary} playbook={playbook} />}
      </QueryView>
    </Page>
  );
}

function SummaryView({ summary, playbook }: { summary: Summary; playbook: string }) {
  const { calls, date, findings, respondents, status, updated_at, waiting } = summary;
  return (
    <>
      <div className="split">
        <div>
          <p>{today.shown(formatDate(date))}</p>
          {updated_at && <p className="muted">{today.changed(formatDateTime(updated_at))}</p>}
        </div>
        <div className="actions">
          <Tag tone="attention" text={respondents} />
          <Tag tone={status === "final" ? "neutral" : "info"} text={today.statuses[status]} />
        </div>
      </div>
      <Section title={today.calls}>
        <CallCounts counts={calls} date={date} playbook={playbook} />
      </Section>
      <Section title={today.findings}>
        <Findings findings={findings} />
      </Section>
      <Section title={today.waiting}>
        <WaitingList waiting={waiting} />
      </Section>
    </>
  );
}
