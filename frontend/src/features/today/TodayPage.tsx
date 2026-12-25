import { useQuery } from "@tanstack/react-query";
import { useSearchParam } from "../../app/router.tsx";
import { DayStepper } from "../../components/DayStepper.tsx";
import { Page } from "../../components/Page.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { Section } from "../../components/Section.tsx";
import { Segmented } from "../../components/Segmented.tsx";
import { todayInIndia } from "../../format.ts";
import { dayFrom } from "../../json.ts";
import { strings } from "../../strings/index.ts";
import { playbooksQuery } from "../playbooks/queries.ts";
import { CallCounts } from "./CallCounts.tsx";
import { Decisions } from "./Decisions.tsx";
import { Findings } from "./Findings.tsx";
import { summaryQuery, type Summary } from "./queries.ts";
import { Problems } from "./Problems.tsx";

const { today } = strings;

export function TodayPage() {
  const [dateParam, setDate] = useSearchParam("date");
  const [playbook, setPlaybook] = useSearchParam("playbook");
  const { data: playbooks = [] } = useQuery(playbooksQuery);
  const chosenDay = dayFrom(dateParam);
  const query = useQuery(summaryQuery(chosenDay, playbook || null));
  const latest = todayInIndia();
  return (
    <Page
      title={today.title}
      intro={today.intro}
      aside={
        <DayStepper
          value={chosenDay ?? query.data?.date ?? latest}
          max={latest}
          onChange={(chosen) => setDate(chosen === latest ? "" : chosen)}
        />
      }
    >
      <div className="list-controls">
        <Segmented
          label={strings.playbooks.filter}
          options={[
            { value: "", label: today.allPlaybooks },
            ...playbooks.map(({ id, name }) => ({ value: id, label: name })),
          ]}
          value={playbook}
          onChange={setPlaybook}
        />
      </div>
      <QueryView query={query}>
        {(summary) => <SummaryView summary={summary} playbook={playbook} />}
      </QueryView>
    </Page>
  );
}

function SummaryView({ summary, playbook }: { summary: Summary; playbook: string }) {
  const { date, findings, waiting } = summary;
  return (
    <>
      <section className="card" aria-label={today.calls}>
        <CallCounts summary={summary} playbook={playbook} />
      </section>
      <div className="two-columns">
        <div className="column">
          <Decisions date={date} playbook={playbook} total={waiting.proposals.length} />
          <Problems waiting={waiting} />
        </div>
        <Section title={today.findings}>
          <Findings findings={findings} />
        </Section>
      </div>
    </>
  );
}
