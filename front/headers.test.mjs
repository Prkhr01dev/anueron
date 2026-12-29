import assert from "node:assert/strict";
import { once } from "node:events";
import { createServer, request } from "node:http";
import { test } from "node:test";
import { framing, passed, visitorOf } from "./headers.mjs";

test("a visitor cannot pass on our secret or an address of their choice", () => {
  const headers = {
    cookie: "a=b",
    origin: "https://example.test",
    "x-front-secret": "guess",
    "x-visitor-address": "1.1.1.1",
    "x-forwarded-for": "1.1.1.1, 203.0.113.7, 10.0.0.1",
    "cloudfront-viewer-address": "203.0.113.7:62466",
    "cloudfront-viewer-city": "Somewhere",
    "x-forwarded-host": "evil.test",
    host: "evil.test",
  };
  assert.deepEqual(passed(headers), { cookie: "a=b", origin: "https://example.test" });
  assert.equal(visitorOf(headers), "203.0.113.7");
  const long = { "cloudfront-viewer-address": "2001:db8:1:2:3:4:5:6:62466" };
  assert.equal(visitorOf(long), "2001:db8:1:2:3:4:5:6");
  assert.equal(visitorOf({}), "");
});

test("a body stays part of its own request, whatever the method", async () => {
  const seen = [];
  const server = createServer(async (visit, answer) => {
    let body = "";
    for await (const part of visit) body += part;
    seen.push(`${visit.method} ${visit.url} ${body}`);
    answer.end();
  }).listen(0, "127.0.0.1");
  await once(server, "listening");
  const body = "some text";
  for (const method of ["DELETE", "GET", "POST"]) {
    const came = { host: "x", "transfer-encoding": "chunked" };
    const headers = { ...passed(came), ...framing(came) };
    const { port } = server.address();
    const onward = request({ host: "127.0.0.1", port, method, path: "/one", headers });
    onward.end(body);
    const [reply] = await once(onward, "response");
    reply.resume();
    await once(reply, "end");
  }
  server.closeAllConnections();
  server.close();
  assert.deepEqual(seen, [`DELETE /one ${body}`, `GET /one ${body}`, `POST /one ${body}`]);
  assert.deepEqual(framing({ "content-length": "2" }), {});
});
