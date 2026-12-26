import { Link } from "../app/router.tsx";
import { strings } from "../strings/index.ts";

export function Brand() {
  return (
    <Link className="brand" href="/">
      <svg viewBox="0 0 28 28" aria-hidden="true">
        <path d="M3 12v4M8.5 8v12M14 4v20M19.5 8v12M25 12v4" />
      </svg>
      <span className="brand-name">{strings.common.product}</span>
    </Link>
  );
}
