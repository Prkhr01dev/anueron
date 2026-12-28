import { StepMark } from "../../components/Steps.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";

const { howItWorks } = strings.runs;

/** Beside the first rounds, while the page has room for it. */
export function HowItWorks() {
  return (
    <Section title={howItWorks.title}>
      <ol className="round-steps">
        {howItWorks.steps.map(({ title, text }, index) => (
          <li key={title}>
            <StepMark number={index + 1} />
            <span>
              <strong>{title}</strong>
              <span className="muted small block">{text}</span>
            </span>
          </li>
        ))}
      </ol>
    </Section>
  );
}
