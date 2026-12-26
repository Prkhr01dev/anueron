import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { download } from "./download.ts";

const realFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = realFetch;
  Reflect.deleteProperty(globalThis, "document");
});

/** The links that were clicked, as the browser's list of downloads would see them. */
function pageWith(answer: () => Response): { href: string; download: string }[] {
  const clicked: { href: string; download: string }[] = [];
  globalThis.fetch = () => Promise.resolve(answer());
  const createElement = () => {
    const link = { href: "", download: "", click: () => void clicked.push(link) };
    return link;
  };
  Object.assign(globalThis, { document: { createElement } });
  return clicked;
}

void test("a search is not in the address of the downloaded file", async (context) => {
  context.mock.timers.enable({ apis: ["setTimeout"] });
  const headers = { "Content-Disposition": 'attachment; filename="contacts.xlsx"' };
  const clicked = pageWith(() => new Response("rows", { headers }));
  await download("/api/v1/contacts/export.xlsx", { q: "Asha" });
  assert.equal(clicked.length, 1);
  assert.equal(clicked[0]?.download, "contacts.xlsx");
  assert.match(clicked[0].href, /^blob:/);
  context.mock.timers.runAll();
});

void test("an error is shown and never saved as a file", async () => {
  const error = { code: "invalid", message: "Choose other filters.", request_id: "1" };
  const clicked = pageWith(() => Response.json({ error }, { status: 422 }));
  await assert.rejects(download("/api/v1/contacts/export.xlsx", { q: "Asha" }), /other filters/);
  assert.deepEqual(clicked, []);
});
