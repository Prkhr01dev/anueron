import { Icon, type IconName } from "../../components/Icon.tsx";

/** Short things to know before a call, each with its icon. */
export function CallNotes({ notes }: { notes: readonly { icon: IconName; text: string }[] }) {
  return (
    <ul className="grid gap-3">
      {notes.map(({ icon, text }) => (
        <li key={text} className="flex items-start gap-3">
          <span className="mt-px text-faint">
            <Icon name={icon} />
          </span>
          <span className="min-w-0">{text}</span>
        </li>
      ))}
    </ul>
  );
}
