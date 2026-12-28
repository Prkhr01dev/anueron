import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { createQueryClient } from "../../api/queryClient.ts";
import { sessionQuery } from "./session.ts";

const realFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = realFetch;
});

const CONTACTS = ["contacts", "list"];

/** What is left of the first person's contacts after the server gives `answer` for the session. */
async function contactsAfter(answer: Response): Promise<unknown> {
  const client = createQueryClient();
  client.setQueryData(sessionQuery.queryKey, person("a", "owner"));
  client.setQueryData(CONTACTS, ["Asha Stores"]);
  globalThis.fetch = () => Promise.resolve(answer);
  await client.query({ ...sessionQuery, staleTime: 0 });
  const left = client.getQueryData(CONTACTS);
  client.clear();
  return left;
}

function person(id: string, role: "owner" | "manager") {
  return { id, role, email: `${id}@example.test`, name: null, business_name: "Demo" };
}

test("the same person keeps what was read", async () => {
  assert.deepEqual(await contactsAfter(Response.json(person("a", "owner"))), ["Asha Stores"]);
});

test("somebody else, another role or nobody finds nothing of the last person", async () => {
  assert.equal(await contactsAfter(Response.json(person("b", "owner"))), undefined);
  assert.equal(await contactsAfter(Response.json(person("a", "manager"))), undefined);
  assert.equal(await contactsAfter(Response.json({}, { status: 401 })), undefined);
});
