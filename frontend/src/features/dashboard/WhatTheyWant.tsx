import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { Schemas } from "../../api/client.ts";
import { Link } from "../../app/router.tsx";
import { Button } from "../../components/Button.tsx";
import { ShareBar } from "../../components/charts/ShareBar.tsx";
import { DownloadButton } from "../../components/DownloadButton.tsx";
import { Icon } from "../../components/Icon.tsx";
import { ErrorNotice } from "../../components/Notice.tsx";
import { ProductMark } from "../../components/ProductMark.tsx";
import { Row, RowBones, RowList } from "../../components/Row.tsx";
import { Section } from "../../components/Section.tsx";
import { useDownload } from "../../components/useDownload.ts";
import { strings } from "../../strings/index.ts";
import { Nothing, Panel } from "./Block.tsx";
import { Findings } from "./Findings.tsx";
import { answeredIn } from "./figures.ts";
import { filtersOf, findingsQuery, listOf, productsQuery, type Scope } from "./queries.ts";

const { dashboard } = strings;
const { wants } = dashboard;
const SHOWN = 5;

/** What approved orders were for, and whether the questions of the playbooks have answers. */
export function WhatTheyWant({ scope }: { scope: Scope }) {
  const query = useQuery(productsQuery(scope));
  const { data: findings } = useQuery(findingsQuery(scope));
  const [showsAll, setShowsAll] = useState(false);
  const count = query.data?.items.length ?? 0;
  return (
    <Panel
      title={wants.title}
      note={wants.note}
      aside={
        <Link className="text-link small" href="/products">
          {wants.openStock}
        </Link>
      }
      query={query}
      loading={<RowBones rows={3} />}
      foot={
        count > SHOWN && (
          <Button size="small" aria-expanded={showsAll} onClick={() => setShowsAll(!showsAll)}>
            {showsAll ? dashboard.showFewer : dashboard.showAll(count)}
          </Button>
        )
      }
    >
      {({ items }) => (
        <>
          {items.length === 0 && <Nothing>{wants.noProducts}</Nothing>}
          <RowList>
            {items.slice(0, showsAll ? undefined : SHOWN).map((product) => (
              <Product key={`${product.id} ${product.unit}`} product={product} scope={scope} />
            ))}
            {findings && findings.items.length > 0 && (
              <Answers findings={findings.items} scope={scope} />
            )}
          </RowList>
        </>
      )}
    </Panel>
  );
}

interface ProductProps {
  product: Schemas["OrderedProduct"];
  scope: Scope;
}

function Product({ product, scope }: ProductProps) {
  const { id, name, unit, quantity, available, stock_unit, days_left } = product;
  const isSameUnit = unit === stock_unit;
  return (
    <Row
      mark={<ProductMark name={name} />}
      title={name}
      href={listOf("/orders", scope, { product: id })}
      sub={
        <>
          {available === 0 ? wants.noneLeft : wants.stockLeft(available, stock_unit, days_left)}
          {isSameUnit && (
            <ShareBar
              parts={[{ look: "completed", count: quantity }]}
              whole={quantity + available}
            />
          )}
        </>
      }
      end={
        <span>
          <strong className="row-figure">{quantity}</strong>{" "}
          {isSameUnit ? wants.ordered : wants.orderedIn(quantity, unit)}
        </span>
      }
    />
  );
}

interface AnswersProps {
  findings: readonly Schemas["Finding"][];
  scope: Scope;
}

function Answers({ findings, scope }: AnswersProps) {
  const verified = answeredIn(findings);
  return (
    <Row
      mark={
        <span className="product-mark">
          <Icon name="message" look="small" />
        </span>
      }
      title={wants.asked(findings.length)}
      sub={verified === 0 ? wants.noAnswer : wants.answers(verified)}
      end={
        verified === 0 && (
          <Link
            className="text-link small"
            href={listOf("/calls", scope, { needs: "value_check" })}
          >
            {wants.listen}
          </Link>
        )
      }
    />
  );
}

/** Only once an answer is verified. Until then the panel above says that there is none. */
export function WhatTheyAnswered({ scope }: { scope: Scope }) {
  const { data } = useQuery(findingsQuery(scope));
  const excel = useDownload("/api/v1/results/export.xlsx");
  const answered = data?.items.filter(({ sample_size }) => sample_size > 0) ?? [];
  if (answered.length === 0) return null;
  return (
    <Section
      title={wants.findings}
      aside={
        // The file also has what is never counted here, such as free text.
        <DownloadButton isBusy={excel.isBusy} onClick={() => excel.submit(filtersOf(scope))} />
      }
    >
      <ErrorNotice error={excel.error} />
      <Findings findings={answered} />
    </Section>
  );
}
