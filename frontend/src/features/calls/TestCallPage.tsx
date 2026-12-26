import { Page } from "../../components/Page.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";
import { LiveCall } from "./LiveCall.tsx";
import { TestCallSetup } from "./TestCallSetup.tsx";
import { useTestCall } from "./useTestCall.ts";

const { calls } = strings;

export function TestCallPage() {
  const { call, error, start, end, setMuted, reset } = useTestCall();
  return (
    <Page
      title={calls.test.title}
      intro={calls.test.intro}
      back={{ href: "/calls", label: calls.title }}
    >
      {call ? (
        <LiveCall call={call} onEnd={end} onMute={setMuted} onAnother={reset} />
      ) : (
        <div className="two-columns">
          <TestCallSetup error={error} onStart={(chosen) => void start(chosen)} />
          <Section title={calls.test.before}>
            <ul className="items">
              <li className="item">{calls.test.cost}</li>
              <li className="item">{calls.test.microphone}</li>
              <li className="item">{calls.test.leaving}</li>
              <li className="item">{calls.test.afterwards}</li>
            </ul>
          </Section>
        </div>
      )}
    </Page>
  );
}
