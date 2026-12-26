import { Link } from "../../app/router.tsx";
import { useIsPhone } from "../../app/useIsPhone.ts";
import { useWidth } from "./useWidth.ts";

export interface PathPoint {
  key: string;
  label: string;
  value: number;
  href: string;
  /** What became of the rest of the step before, in two short lines. */
  rest: readonly [string, string] | null;
  /** The step at which the most were lost. */
  isWorst: boolean;
}

interface PathChartProps {
  label: string;
  points: readonly PathPoint[];
}

const TOP = 62;
const HEIGHT = 150;
const BAR = 34;

/** How many are left at each step. On a phone it is a list. The numbers open their records. */
export function PathChart({ label, points }: PathChartProps) {
  const isPhone = useIsPhone();
  return isPhone ? (
    <PathList label={label} points={points} />
  ) : (
    <PathFlow label={label} points={points} />
  );
}

function PathFlow({ label, points }: PathChartProps) {
  const { ref, width } = useWidth<HTMLDivElement>();
  const most = Math.max(1, points[0]?.value ?? 0);
  const step = (width - BAR) / Math.max(1, points.length - 1);
  const bottom = TOP + HEIGHT;
  const topOf = (value: number) => bottom - Math.max(2, (value / most) * HEIGHT);
  return (
    <div ref={ref} className="path-flow">
      {width > 0 && (
        <svg width={width} height={bottom + 40} role="group" aria-label={label}>
          {points.map(({ key, value, rest, isWorst }, index) => {
            const before = points[index - 1];
            if (!before || !rest) return null;
            const from = step * (index - 1) + BAR + 2;
            const to = step * index - 2;
            const middle = (from + to) / 2;
            const curve = `C${middle} ${topOf(before.value)} ${middle} ${topOf(value)} ${to} ${topOf(value)}`;
            return (
              <g key={key} className={isWorst ? "path-rest worst" : "path-rest"}>
                <path d={`M${from} ${topOf(before.value)}${curve}V${bottom}H${from}z`} />
                {rest.map((line, row) => (
                  <text key={row} x={middle} y={bottom + 20 + row * 16} textAnchor="middle">
                    {line}
                  </text>
                ))}
              </g>
            );
          })}
          {points.map(({ key, label, value, href }, index) => {
            const isLast = index === points.length - 1;
            const x = isLast ? width : step * index;
            const anchor = isLast ? "end" : "start";
            return (
              <Link key={key} href={href} className="path-step">
                {/* The whole of the step answers, not only its digits. */}
                <rect
                  className="path-slot"
                  x={isLast ? width - 84 : step * index - 4}
                  y={2}
                  width={88}
                  height={bottom - 2}
                  rx={4}
                />
                <text className="path-value" x={x} y={26} textAnchor={anchor}>
                  {value}
                </text>
                <text x={x} y={46} textAnchor={anchor}>
                  {label}
                </text>
                <rect
                  className="data completed"
                  x={step * index}
                  y={topOf(value)}
                  width={BAR}
                  height={bottom - topOf(value)}
                  rx={3}
                />
              </Link>
            );
          })}
        </svg>
      )}
    </div>
  );
}

function PathList({ label, points }: PathChartProps) {
  const most = Math.max(1, points[0]?.value ?? 0);
  return (
    <ol className="path-list" aria-label={label}>
      {points.map(({ key, label, value, href, rest, isWorst }) => (
        <li key={key}>
          <Link href={href}>
            <strong>{value}</strong>
            <span>
              {label}{" "}
              {rest && <span className={isWorst ? "worst" : "faint"}>{rest.join(" ")}</span>}
            </span>
            <Meter value={value} outOf={most} />
          </Link>
        </li>
      ))}
    </ol>
  );
}

interface MeterProps {
  value: number;
  outOf: number;
  look?: string;
}

/** Repeats a number that is written beside it, so screen readers skip it. */
export function Meter({ value, outOf, look = "completed" }: MeterProps) {
  const share = outOf > 0 ? Math.min(1, value / outOf) : 0;
  return (
    <svg className="meter" viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true">
      <rect className="data rest" width="100" height="8" />
      <rect className={`data ${look}`} width={share * 100} height="8" />
    </svg>
  );
}
