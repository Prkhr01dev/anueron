import { useUser } from "../../app/user.ts";
import { StepMark } from "../../components/Steps.tsx";
import { Section } from "../../components/Section.tsx";
import { strings } from "../../strings/index.ts";

const { empty, howItWorks } = strings.runs;

/** Beside the first rounds, while the page has room for it. */
export function HowItWorks() {
  const isOwner = useUser().role === "owner";
  return (
    <Section title={howItWorks.title} {...(!isOwner && { foot: empty.text })}>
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
