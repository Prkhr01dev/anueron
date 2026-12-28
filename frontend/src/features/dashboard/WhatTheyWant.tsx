import { Tag } from "../../components/Tag.tsx";
import { useQuery } from "@tanstack/react-query";
import { urlOf, type Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { Meter } from "../../components/charts/PathChart.tsx";
import { DownloadButton } from "../../components/DownloadButton.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { useDownload } from "../../components/useDownload.ts";
import { strings } from "../../strings/index.ts";
import { Part, Question, type SectionProps } from "./Block.tsx";
import { Findings } from "./Findings.tsx";
import { filtersOf, findingsQuery, listOf, productsQuery, type Scope } from "./queries.ts";

const { wants } = strings.dashboard;
/** A full line. More than three weeks of stock looks the same. */
const LONG_DAYS = 21;
const SOON_DAYS = 7;

/** Section 4. Its two parts have a request each. */
export function WhatTheyWant({ scope, hasBefore, isOptional }: SectionProps) {
  const products = useQuery(productsQuery(scope));
  const findings = useQuery(findingsQuery(scope));
  const noProducts = products.data?.items.length === 0;
  const noFindings = findings.data?.items.length === 0;
  const isLoading = products.isPending || findings.isPending;
  if (isOptional && (isLoading || (noProducts && noFindings))) return null;
  return (
    <Question title={wants.title}>
      {noProducts && noFindings ? (
        <p className="muted">{wants.noProducts}</p>
      ) : (
        <div className={noProducts || noFindings ? undefined : "dash-pair"}>
          {!noProducts && (
            <div>
              <Part name={wants.products} query={products}>
                {({ items }) => <Products products={items} scope={scope} hasBefore={hasBefore} />}
              </Part>
            </div>
          )}
          {!noFindings && (
            <div>
              <Part name={wants.findings} query={findings}>
                {({ items }) => (
                  <>
                    {/* The file also has what is never counted here, such as free text. */}
                    <Results scope={scope} />
                    <Findings findings={items} />
                  </>
                )}
              </Part>
            </div>
          )}
        </div>
      )}
    </Question>
  );
}

/** What the answers below are counted from: each answer with its status, and a link to hear it. */
function Results({ scope }: { scope: Scope }) {
  const excel = useDownload("/api/v1/results/export.xlsx");
  return (
    <>
      <div className="dash-sub">
        <h3>{wants.findings}</h3>
        <DownloadButton isBusy={excel.isBusy} onClick={() => excel.submit(filtersOf(scope))} />
      </div>
      <ErrorNotice error={excel.error} />
    </>
  );
}

type Product = Schemas["OrderedProduct"];

interface ProductsProps {
  products: readonly Product[];
  scope: Scope;
  hasBefore: boolean;
}

function Products({ products, scope, hasBefore }: ProductsProps) {
  return (
    <table className="dash-table">
      <caption className="visually-hidden">{wants.products}</caption>
      <thead>
        <tr>
          <th scope="col">{wants.ordered}</th>
          <th scope="col" className="number">
            {wants.quantity}
          </th>
          {hasBefore && <th scope="col">{wants.change}</th>}
          <th scope="col" className="number">
            {wants.stock}
          </th>
          <th scope="col">{wants.lasts}</th>
        </tr>
      </thead>
      <tbody>
        {products.map((product) => {
          const { id, name, unit, quantity, previous_quantity, available } = product;
          return (
            <tr key={`${id} ${unit}`}>
              <th scope="row">
                <Link href={listOf("/orders", scope, { product: id })}>{name}</Link>
              </th>
              <td className="number">
                {quantity} <span className="faint">{wants.unitOf(quantity, unit)}</span>
              </td>
              {hasBefore && (
                <td className="faint small">{wants.compared(quantity, previous_quantity)}</td>
              )}
              <td className="number">
                <Link href={urlOf("/products", { query: { ids: id } })}>
                  {available} <span className="phone-only faint">{wants.inStock}</span>
                </Link>
              </td>
              <td className="lasts">
                <Lasts product={product} />
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

function Lasts({ product: { available, days_left, unit, stock_unit } }: { product: Product }) {
  if (available === 0) return <Runway days={0} text={wants.noneLeft} isSoon />;
  if (days_left === null) {
    return (
      <span className="faint small">
        {unit === stock_unit ? wants.noEstimate : wants.otherUnit}
      </span>
    );
  }
  return <Runway days={days_left} text={wants.left(days_left)} isSoon={days_left <= SOON_DAYS} />;
}

function Runway({ days, text, isSoon }: { days: number; text: string; isSoon: boolean }) {
  return (
    <span className="runway">
      <Meter value={days} outOf={LONG_DAYS} look={isSoon ? "not_reached" : "completed"} />
      {isSoon ? <Tag tone="attention" text={text} /> : <span className="muted small">{text}</span>}
    </span>
  );
}
