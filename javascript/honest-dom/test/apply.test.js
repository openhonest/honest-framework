// Conformance for apply() (honest-DOM spec §2.2). apply writes a state object back to the DOM through
// a manifest and an injected query. Only entries with a write shortcut and a key present in the state
// are written; the writer sets the property on every matching element. The query is the boundary,
// passed in, so apply is testable with plain-object elements and no real DOM.
import { test } from "node:test";
import assert from "node:assert/strict";
import { apply, collect } from "../src/index.js";

const queryFrom = (matches) => (selector) => matches[selector] ?? [];

test("writes the state value to every matching element", () => {
  const one = {};
  const two = {};
  const query = queryFrom({ ".name": [one, two] });
  apply({ name: { selector: ".name", write: "value" } }, { name: "Ada" }, query);
  assert.equal(one.value, "Ada");
  assert.equal(two.value, "Ada");
});

test("an entry without a write shortcut is skipped", () => {
  const el = {};
  const query = queryFrom({ "#read-only": [el] });
  apply({ ro: { selector: "#read-only", read: "value" } }, { ro: "x" }, query);
  assert.equal(el.value, undefined);
});

test("a key absent from the state is skipped (partial application)", () => {
  const el = {};
  const query = queryFrom({ "#a": [el] });
  apply({ a: { selector: "#a", write: "value" } }, {}, query);
  assert.equal(el.value, undefined);
});

test("a custom function write is used directly", () => {
  const el = { dataset: {} };
  const query = queryFrom({ "#el": [el] });
  apply({ n: { selector: "#el", write: (e, v) => (e.dataset.n = String(v)) } }, { n: 7 }, query);
  assert.equal(el.dataset.n, "7");
});


test("a collected array round-trips distinct values in query order", () => {
  const elements = [{ value: "Grace" }, { value: "Ada" }];
  const query = queryFrom({ ".name": elements });
  const manifest = { names: { selector: ".name", read: "value", write: "value" } };
  const snapshot = collect(manifest, query);
  assert.deepEqual(snapshot, { names: ["Grace", "Ada"] });
  apply(manifest, snapshot, query);
  assert.deepEqual(collect(manifest, query), snapshot);
  elements[0].value = "edited";
  apply(manifest, snapshot, query);
  assert.deepEqual(elements.map(({ value }) => value), snapshot.names);
});

test("arrays write only present entries with corresponding matches", () => {
  const elements = [{ value: "left" }, { value: "middle" }, { value: "right" }];
  const query = queryFrom({ ".values": elements });
  const manifest = { values: { selector: ".values", write: "value" } };
  const sparse = ["first"];
  sparse[2] = "third";
  sparse[3] = "extra";
  apply(manifest, { values: sparse }, query);
  apply(manifest, { values: ["second pass"] }, query);
  apply(manifest, { values: [] }, query);
  assert.deepEqual(elements.map(({ value }) => value), ["second pass", "middle", "third"]);
});

test("a single custom writer receives the original array value", () => {
  const element = { value: ["Ada", "Grace"] };
  const query = queryFrom({ "#only": [element] });
  const manifest = { name: { selector: "#only", read: (el) => el.value, write: (el, value) => (el.value = value) } };
  const snapshot = collect(manifest, query);
  const previous = element.value;
  apply(manifest, snapshot, query);
  assert.strictEqual(element.value, previous);
});
