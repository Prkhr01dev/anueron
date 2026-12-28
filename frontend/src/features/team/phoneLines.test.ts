import assert from "node:assert/strict";
import { test, type TestContext } from "node:test";
import { QueryClient, QueryObserver } from "@tanstack/react-query";
import type { Schemas } from "../../api/client.ts";
import { ApiError } from "../../api/errors.ts";
import { strings } from "../../strings/index.ts";
import { answering, phoneLinesQuery, refusalOf, setManager } from "./phoneLines.ts";

const TYPED = "+915550005678";

/** A server with one line. `refuse` answers a change instead of saving it. */
function setUp(context: TestContext, refuse?: () => Response, savesAnyway = false) {
  const line = { id: "line", phone_last4: "1234", manager_phone_last4: null as string | null };
  const sent: unknown[] = [];
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  context.after(() => client.clear());
  context.mock.method(
    globalThis,
    "fetch",
    (_: unknown, init: { method?: string; body?: string }) => {
      if (init.method !== "PUT") return Promise.resolve(Response.json([{ ...line }]));
      const body = JSON.parse(init.body ?? "") as { phone: string | null };
      sent.push(body);
      if (!refuse || savesAnyway) line.manager_phone_last4 = body.phone?.slice(-4) ?? null;
      return Promise.resolve(refuse?.() ?? new Response(null, { status: 204 }));
    },
  );
  const shown = new QueryObserver(client, phoneLinesQuery);
  context.after(shown.subscribe(() => undefined));
  const onScreen = () => client.getQueryData(phoneLinesQuery.queryKey)?.[0]?.manager_phone_last4;
  return { client, sent, onScreen };
}

function refusal(status: number, code: string, message: string) {
  return () => Response.json({ error: { code, message, request_id: "r" } }, { status });
}

async function failureOf(change: Promise<unknown>): Promise<Error> {
  const error: unknown = await change.then(
    () => null,
    (reason: unknown) => reason,
  );
  assert.ok(error instanceof ApiError);
  return error;
}

void test("a number is set, changed and removed, and only its last digits stay", async (context) => {
  const { client, sent, onScreen } = setUp(context);
  assert.equal(await setManager(client, "line", TYPED), "5678");
  assert.equal(onScreen(), "5678");
  assert.equal(await setManager(client, "line", "+915550009012"), "9012");
  assert.equal(onScreen(), "9012");
  const kept = JSON.stringify(
    client
      .getQueryCache()
      .getAll()
      .map(({ state }) => state),
  );
  assert.ok(!kept.includes("555000"));
  assert.equal(await setManager(client, "line", null), null);
  assert.equal(onScreen(), null);
  assert.deepEqual(sent.at(-1), { phone: null });
});

void test("a refused number is explained below the field in the server's words", async (context) => {
  const words = "The AI answers this number. Give the number of a person.";
  const { client } = setUp(context, refusal(409, "conflict", words));
  assert.equal(refusalOf(await failureOf(setManager(client, "line", TYPED))), words);
});

void test("a number that is no number is explained without the name of our field", () => {
  const problems = new Map([["phone", "must be a 10-digit Indian mobile number"]]);
  const error = new ApiError("invalid_input", 422, "phone: must be", "r", problems);
  assert.equal(refusalOf(error), "Must be a 10-digit Indian mobile number.");
});

void test("with an unknown outcome it is sent once, and the page shows what was saved", async (context) => {
  const { client, sent, onScreen } = setUp(context, refusal(500, "internal", "Failed."), true);
  await client.query(phoneLinesQuery);
  const error = await failureOf(setManager(client, "line", TYPED));
  assert.equal(refusalOf(error), null);
  assert.equal(error.message, strings.errors.changeUnknown);
  assert.equal(sent.length, 1);
  await client.query({ ...phoneLinesQuery, staleTime: 0 });
  assert.equal(onScreen(), "5678");
});

void test("only a published playbook for incoming calls can answer a number", () => {
  const playbook = (id: string, published: number | null, direction: string) =>
    ({ id, published_version: published, spec: { direction } }) as Schemas["PlaybookSummary"];
  const all = [
    playbook("in", 1, "inbound"),
    playbook("both", 2, "both"),
    playbook("out", 1, "outbound"),
    playbook("draft", null, "inbound"),
  ];
  assert.deepEqual(
    answering(all).map(({ id }) => id),
    ["in", "both"],
  );
});
