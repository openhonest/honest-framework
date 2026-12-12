// Conformance for observe/on (honest-DOM spec §2.3-2.4). The shared MutationObserver, the event
// delegation, and the rAF batching are the injected bus's: bus.onMutation(h) and bus.onEvent(type, h)
// subscribe and return an unsubscribe; bus.schedule(fn) batches. observe only picks the per-entry
// strategy (value -> input, checked -> change, watch override, else mutation) and wires the
// collect-and-callback through the bus, so it stays free of addEventListener and mutable batching state.
import { test } from "node:test";
import assert from "node:assert/strict";
import { observe, on } from "../src/index.js";

const makeBus = () => {
  const subs = [];
  const scheduled = [];
  return {
    onMutation(handler) {
      const sub = { kind: "mutation", handler, active: true };
      subs.push(sub);
      return () => (sub.active = false);
    },
    onEvent(type, handler) {
      const sub = { kind: "event", type, handler, active: true };
      subs.push(sub);
      return () => (sub.active = false);
    },
    schedule(fn) {
      scheduled.push(fn);
      fn();
    },
    subs,
    scheduled,
  };
};

test("on subscribes the callback to raw mutations and returns the unsubscribe", () => {
  const bus = makeBus();
  const cb = () => {};
  const unsub = on(cb, bus);
  assert.equal(bus.subs.length, 1);
  assert.equal(bus.subs[0].kind, "mutation");
  assert.equal(bus.subs[0].handler, cb);
  unsub();
  assert.equal(bus.subs[0].active, false);
});

test("observe subscribes each entry by its read strategy", () => {
  const bus = makeBus();
  const manifest = {
    v: { selector: "#v", read: "value" },
    c: { selector: "#c", read: "checked" },
    t: { selector: "#t", read: "text" },
    w: { selector: "#w", read: "text", watch: "custom" },
  };
  observe(manifest, () => {}, bus, () => []);
  const strategy = bus.subs.map((s) => (s.kind === "event" ? s.type : "mutation"));
  assert.deepEqual(strategy, ["input", "change", "mutation", "custom"]);
});

test("observe fires the callback with fresh collected state via both the event and mutation branches", () => {
  const bus = makeBus();
  let got;
  const value = { value: "hi", contains: (target) => target === value };
  const text = { textContent: "yo", contains: (target) => target === text };
  const query = (sel) => ({ "#v": [value], "#t": [text] })[sel];
  const manifest = { v: { selector: "#v", read: "value" }, t: { selector: "#t", read: "text" } };
  const unsub = observe(manifest, (state) => (got = state), bus, query);
  bus.subs[0].handler({ target: value });
  assert.deepEqual(got, { v: "hi", t: "yo" });
  bus.subs[1].handler([{ target: text, addedNodes: [], removedNodes: [] }]);
  assert.deepEqual(got, { v: "hi", t: "yo" });
  assert.equal(bus.scheduled.length, 2);
  unsub();
  assert.equal(bus.subs[0].active, false);
  assert.equal(bus.subs[1].active, false);
});

test("observe reports only affected keys, batches them in a frame, and cancels pending delivery", () => {
  const bus = makeBus();
  bus.schedule = (frame) => bus.scheduled.push(frame);
  const value = { value: "new", contains: (target) => target === value };
  const checked = { checked: true, contains: (target) => target === checked };
  const events = [];
  const manifest = {
    v: { selector: "#v", read: "value" },
    c: { selector: "#c", read: "checked" },
  };
  const stop = observe(manifest, (...event) => events.push(event), bus, (selector) =>
    ({ "#v": [value], "#c": [checked] })[selector]);
  bus.subs[0].handler({ target: {} });
  assert.equal(bus.scheduled.length, 0);
  bus.subs[0].handler({ target: value });
  bus.subs[0].handler({ target: value });
  bus.subs[1].handler({ target: checked });
  assert.equal(bus.scheduled.length, 1);
  bus.scheduled.shift()();
  assert.deepEqual(events, [[{ v: "new", c: true }, ["v", "c"]]]);
  bus.subs[1].handler({ target: checked });
  stop();
  bus.scheduled.shift()();
  assert.equal(events.length, 1);
});

test("observe covers changes in removed and inserted subtrees and ignores unrelated nodes", () => {
  const bus = makeBus();
  const events = [];
  const manifest = { tag: { selector: "#tag", read: "text" } };
  observe(manifest, (...event) => events.push(event), bus, () => []);
  const notify = bus.subs[0].handler;
  notify([{ target: {}, addedNodes: [{}], removedNodes: [] }]);
  assert.deepEqual(events, []);
  notify([{ target: {}, addedNodes: [{ matches: (selector) => selector === "#tag" }], removedNodes: [] }]);
  notify([{ target: {}, addedNodes: [], removedNodes: [{ matches: () => false, querySelector: (selector) => selector === "#tag" }] }]);
  assert.deepEqual(events, [[{ tag: null }, ["tag"]], [{ tag: null }, ["tag"]]]);
});
