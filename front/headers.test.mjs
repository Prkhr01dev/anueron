import assert from "node:assert/strict";
import { test } from "node:test";
import { passed, visitorOf } from "./headers.mjs";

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
