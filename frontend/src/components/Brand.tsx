import { Link } from "../app/router.tsx";
import { strings } from "../strings/index.ts";

/** Leads to the app, or with `href` to another site. */
export function Brand({ href }: { href?: string }) {
  const mark = (
    <>
      <svg viewBox="0 0 28 28" aria-hidden="true">
        <path d="M3 12v4M8.5 8v12M14 4v20M19.5 8v12M25 12v4" />
      </svg>
      <span className="brand-name">{strings.common.product}</span>
    </>
  );
  return href ? (
    <a className="brand" href={href}>
      {mark}
    </a>
  ) : (
    <Link className="brand" href="/">
      {mark}
    </Link>
  );
}
