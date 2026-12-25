import { Link } from "../app/router.tsx";
import { strings } from "../strings/index.ts";

export function Brand() {
  return (
    <Link className="brand" href="/">
      <svg viewBox="0 0 28 20" aria-hidden="true">
        <path d="M2 8v4M8 4v12M14 1v18M20 5v10M26 8v4" />
      </svg>
      {strings.common.product}
    </Link>
  );
}
