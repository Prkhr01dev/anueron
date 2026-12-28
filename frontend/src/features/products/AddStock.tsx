import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, type Schemas } from "../../api/client.ts";
import { usePages } from "../../api/usePages.ts";
import { useSubmit } from "../../api/useSubmit.ts";
import { href } from "../../app/match.ts";
import { Link } from "../../app/router.tsx";
import { useUser } from "../../app/user.ts";
import { Button } from "../../components/Button.tsx";
import { TextField } from "../../components/Field.tsx";
import { Form } from "../../components/Form.tsx";
import { Paged } from "../../components/Paged.tsx";
import { QueryView } from "../../components/QueryView.tsx";
import { SavedNote } from "../../components/SavedNote.tsx";
import { formatDateTime } from "../../format.ts";
import { unitOf } from "../../strings/counted.ts";
import { strings } from "../../strings/index.ts";
import { callPeople } from "../runs/handOver.ts";
import { PRODUCTS_KEY } from "./queries.ts";

type Product = Schemas["ProductDetail"];
type Waiting = Schemas["WaitingRequest"];

const { products, contacts } = strings;
const { arrival, waiting } = products;
const MOST = 1_000_000;

interface AddStockProps {
  product: Product;
  /** The product as the server now has it. */
  onAdded: (product: Product) => void;
}

/** For goods that arrived. Orders and calls change stock only through Approvals. */
export function AddStock({ product, onAdded }: AddStockProps) {
  const { id, name, available, unit } = product;
  const [added, setAdded] = useState("");
  const [result, setResult] = useState("");
  const client = useQueryClient();
  const add = useSubmit({
    send: () =>
      api("post", "/api/v1/products/{product_id}/stock", {
        path: { product_id: id },
        body: { added: Number(added), seen_available: available },
      }),
    onSuccess: (changed) => {
      setAdded("");
      onAdded(changed);
      setResult(arrival.added(Number(added), unitOf(Number(added), unit), name));
      return Promise.all([
        client.invalidateQueries({ queryKey: PRODUCTS_KEY }),
        client.invalidateQueries({ queryKey: ["dashboard"] }),
        client.invalidateQueries({ queryKey: ["proposals"] }),
      ]);
    },
  });
  return (
    <Form
      error={add.error}
      onSubmit={() => {
        setResult("");
        add.submit();
      }}
    >
      <TextField
        label={arrival.label(unitOf(2, unit))}
        hint={arrival.hint}
        type="number"
        inputMode="numeric"
        min={1}
        max={MOST}
        step={1}
        required
        value={added}
        onChange={setAdded}
      />
      <div className="actions">
        <Button type="submit" look="dark" isBusy={add.isBusy}>
          {arrival.add}
        </Button>
        <SavedNote text={result} />
      </div>
    </Form>
  );
}

/** Whoever asked for it on a call and has no answer yet. Nothing while nobody waits. */
export function WhoWaits({ product: { id, name, available, unit } }: { product: Product }) {
  const isOwner = useUser().role === "owner";
  const path = { product_id: id };
  const pages = usePages({
    queryKey: [...PRODUCTS_KEY, "waiting", id],
    load: (query, signal) =>
      api("get", "/api/v1/products/{product_id}/waiting", { path, query, signal }),
  });
  // Everyone on every page, each once. The server knows who may be called.
  const toCall = useQuery({
    queryKey: [...PRODUCTS_KEY, "waiting-people", id],
    queryFn: ({ signal }) =>
      api("get", "/api/v1/products/{product_id}/waiting/people", { path, signal }),
  });
  // Nobody waits, or it is not known yet. An empty later page goes back by itself.
  if (pages.data ? pages.data.length === 0 && pages.page === 1 : !pages.error) return null;
  return (
    <section>
      <h3>{waiting.title}</h3>
      <QueryView query={pages}>
        {(requests) => (
          <div className="stack">
            <Paged label={waiting.title} pages={pages}>
              <ul className="lines">
                {requests.map((request) => (
                  <li key={request.proposal_id}>
                    <Request unit={unit} {...request} />
                  </li>
                ))}
              </ul>
            </Paged>
            <QueryView query={toCall}>
              {({ count, items }) => (
                <>
                  {available > 0 && isOwner && count > 0 && (
                    <Button look="dark" onClick={() => callPeople(items, waiting.message(name))}>
                      {waiting.call(items.length)}
                    </Button>
                  )}
                  {count > items.length && (
                    <p className="muted">{waiting.oneRun(items.length, count)}</p>
                  )}
                  <p className="muted">{hintFor(available, isOwner, count)}</p>
                </>
              )}
            </QueryView>
          </div>
        )}
      </QueryView>
    </section>
  );
}

function hintFor(available: number, isOwner: boolean, people: number): string {
  if (people === 0) return waiting.noneCallable;
  if (available === 0) return waiting.notYet;
  return isOwner ? waiting.callHint : waiting.askOwner;
}

function Request({
  proposal_id,
  quantity,
  contact,
  can_call,
  created_at,
  unit,
}: Waiting & { unit: string }) {
  return (
    <>
      <span>
        <Link className="text-link" href={href("/approvals/:id", { id: proposal_id })}>
          {contact ? (contact.name ?? contacts.phone(contact.phone_last4)) : waiting.testCall}
        </Link>
        <span className="muted small block">
          {formatDateTime(created_at)}
          {contact && !can_call && ` · ${waiting.mayNotCall}`}
        </span>
      </span>
      <strong className="no-wrap">
        {quantity === null ? waiting.howManyOpen : `${quantity} ${unitOf(quantity, unit)}`}
      </strong>
    </>
  );
}
