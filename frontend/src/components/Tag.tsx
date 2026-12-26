import { Icon, type IconName } from "./Icon.tsx";

export type Tone = "neutral" | "info" | "good" | "attention" | "danger";

const ICONS: Record<Tone, IconName> = {
  neutral: "unsaid",
  info: "clock",
  good: "verified",
  attention: "warning",
  danger: "failed",
};

interface TagProps {
  tone?: Tone;
  text: string;
  /** Where the tone's own icon would say something else. */
  icon?: IconName;
}

/** A status: an icon and a word. The colour only repeats what they say. */
export function Tag({ tone = "neutral", text, icon = ICONS[tone] }: TagProps) {
  return (
    <span className={`status ${tone}`}>
      <Icon name={icon} look="small" />
      {text}
    </span>
  );
}
