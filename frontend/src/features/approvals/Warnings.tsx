import type { Schemas } from "../../api/client.ts";
import { urlOf } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { Notice } from "../../components/Notice.tsx";
import { strings } from "../../strings/index.ts";
import { joinEqual, warningsOf } from "./bulk.ts";
import { shortOf } from "./lines.ts";

const { short: text } = strings.approvals;

interface WarningsProps {
  proposal: Schemas["ProposalDetail"];
}

/** What to be careful about before approving. */
export function Warnings({ proposal }: WarningsProps) {
  const warnings = joinEqual(warningsOf(proposal));
  const short = shortOf(proposal);
  const ids = short.map(({ productId }) => productId).join(",");
  return (
    <>
      {short.length > 0 && (
        <Notice tone="attention">
          {short.map((each) => (
            <p key={each.productId}>{text.product(each.name, text.one(each))}</p>
          ))}
          <Link className="text-link" href={urlOf("/products", { query: { ids } })}>
            {text.addStock}
          </Link>
        </Notice>
      )}
      {warnings.length > 0 && (
        <Notice tone="attention">
          {warnings.map((warning) => (
            <p key={warning}>{warning}</p>
          ))}
        </Notice>
      )}
    </>
  );
}
