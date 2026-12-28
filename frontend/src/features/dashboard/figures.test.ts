import assert from "node:assert/strict";
import { test } from "node:test";
import {
  barsOf,
  busiestHours,
  hourGridOf,
  linked,
  needsOf,
  pathOf,
  roomFor,
  shadeOf,
} from "./figures.ts";

const PATH = {
  calls: 20,
  completed: 15,
  with_request: 12,
  with_approved_request: 2,
  with_order: 1,
  waiting: 8,
};

void test("calls that still wait are not lost", () => {
  const steps = pathOf(PATH);
  assert.deepEqual(
    steps.map(({ lost }) => lost),
    [0, 5, 3, 2, 0],
  );
  assert.deepEqual(
    steps.filter(({ isWorst }) => isWorst).map(({ name }) => name),
    ["completed"],
  );
});

void test("without a single largest loss none is named", () => {
  const equal = { ...PATH, completed: 17, with_request: 14, waiting: 9 };
  assert.ok(pathOf(equal).every(({ isWorst }) => !isWorst));
  const none = { ...PATH, calls: 0, completed: 0, with_request: 0, waiting: 0 };
  assert.ok(
    pathOf({ ...none, with_approved_request: 0, with_order: 0 }).every(({ isWorst }) => !isWorst),
  );
});

const day = (number: number) => ({
  date: new Date(Date.UTC(2026, 9, number)).toISOString().slice(0, 10),
  completed: number,
  ended_early: 1,
  not_reached: 0,
  processing: 0,
});
const daysUntil = (count: number) => Array.from({ length: count }, (_, index) => day(index + 1));

void test("up to 45 days have a bar each", () => {
  const bars = barsOf(daysUntil(45), Array<number>(45).fill(2));
  assert.equal(bars.length, 45);
  assert.deepEqual(bars[1], {
    span: { first: "2026-10-02", last: "2026-10-02" },
    values: { completed: 2, ended_early: 1, not_reached: 0, processing: 0 },
    before: 2,
  });
});

void test("more days become weeks with the same totals", () => {
  const days = daysUntil(50);
  const bars = barsOf(days, Array<number>(50).fill(2));
  assert.equal(bars.length, 8);
  assert.deepEqual(bars[0]?.span, { first: "2026-10-01", last: "2026-10-07" });
  assert.deepEqual(bars[7]?.span, { first: "2026-11-19", last: "2026-11-19" });
  const sum = (numbers: number[]) => numbers.reduce((all, number) => all + number, 0);
  assert.equal(sum(bars.map(({ values }) => values.completed)), sum(days.map((d) => d.completed)));
  assert.equal(sum(bars.map(({ before }) => before)), 100);
});

void test("the figures of the server's sentence become links, and its words stay", () => {
  const calls = { text: "21 calls", href: "/calls" };
  const orders = { text: "1 order", href: "/orders" };
  assert.deepEqual(linked("21 calls, 9 completed. 1 order approved.", [calls, orders]), [
    calls,
    ", 9 completed. ",
    orders,
    " approved.",
  ]);
  assert.deepEqual(linked("121 calls and 1 orders.", [calls, orders]), ["121 calls and 1 orders."]);
});

const CELLS = [
  { weekday: 1, hour: 9, calls: 1 },
  { weekday: 1, hour: 12, calls: 8 },
  { weekday: 3, hour: 11, calls: 2 },
];

void test("the grid covers every weekday and every hour in between", () => {
  const { hours, rows, most } = hourGridOf(CELLS);
  assert.deepEqual(hours, [9, 10, 11, 12]);
  assert.equal(rows.length, 7);
  assert.deepEqual(rows[0]?.calls, [1, 0, 0, 8]);
  assert.deepEqual(rows[2]?.calls, [0, 0, 2, 0]);
  assert.deepEqual(
    [0, 1, 2, 8].map((calls) => shadeOf(calls, most)),
    [0, 1, 2, 5],
  );
});

void test("the busiest hours are counted over all weekdays", () => {
  assert.deepEqual(busiestHours(CELLS), { hours: [12], calls: 8 });
  const more = [...CELLS, { weekday: 5, hour: 9, calls: 7 }];
  assert.deepEqual(busiestHours(more), { hours: [9, 12], calls: 8 });
  assert.deepEqual(busiestHours([]), { hours: [], calls: 0 });
});

void test("only what is not zero needs somebody", () => {
  const nothing = {
    requests: { count: 0, oldest_at: null },
    value_calls: 0,
    unread_calls: 0,
    unknown_calls: 0,
    message_problems: 0,
    late_orders: 0,
    orders_due_today: 0,
    empty_products: 0,
    running_out: [],
  };
  assert.deepEqual(needsOf(nothing), []);
  assert.deepEqual(needsOf({ ...nothing, unknown_calls: 1, value_calls: 2 }), [
    { name: "value_calls", count: 2 },
    { name: "unknown_calls", count: 1 },
  ]);
});

void test("in a few calls no step is called the worst", () => {
  const few = { ...PATH, calls: 15, completed: 10, waiting: 0 };
  assert.ok(pathOf(few).every(({ isWorst }) => !isWorst));
});

void test("the people to talk to fit into five rows, the most urgent first", () => {
  assert.deepEqual(roomFor({ missed: 1, unnamed: 2, quiet: 0, regular: 0 }), {
    missed: 1,
    unnamed: 2,
    quiet: 0,
    regular: 0,
  });
  assert.deepEqual(roomFor({ missed: 9, unnamed: 9, quiet: 9, regular: 9 }), {
    missed: 3,
    unnamed: 0,
    quiet: 2,
    regular: 0,
  });
  assert.deepEqual(roomFor({ missed: 0, unnamed: 1, quiet: 1, regular: 9 }), {
    missed: 0,
    unnamed: 1,
    quiet: 1,
    regular: 3,
  });
});
