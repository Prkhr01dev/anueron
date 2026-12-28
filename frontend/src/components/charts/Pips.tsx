import { totalOf, type PartOfWhole } from "./parts.ts";
import { ShareBar } from "./ShareBar.tsx";

/** More of them are not counted by eye any more. */
const MOST = 24;
const PIP = { width: 6, height: 16, step: 9 };

/** One mark for each thing while there are few, and a bar when there are many. */
export function Pips({ parts }: { parts: readonly PartOfWhole[] }) {
  const total = totalOf(parts);
  if (total === 0) return null;
  if (total > MOST) return <ShareBar parts={parts} />;
  const looks = parts.flatMap(({ look, count }) => Array.from({ length: count }, () => look));
  return (
    <svg
      className="pips"
      width={total * PIP.step - (PIP.step - PIP.width)}
      height={PIP.height}
      aria-hidden="true"
    >
      {looks.map((look, index) => (
        <rect
          key={index}
          className={`data ${look}`}
          x={index * PIP.step}
          width={PIP.width}
          height={PIP.height}
          rx={PIP.width / 2}
        />
      ))}
    </svg>
  );
}
