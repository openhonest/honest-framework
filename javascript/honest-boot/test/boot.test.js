// Conformance for boot (honest-boot spec §4, step 6): the lifecycle orchestrator — one activation on
// start, then re-activation whenever the shared observer (honest.bridge) reports a change, scoped to the
// changed subtree (an HTMX swap). The observer subscription is injected, so boot is unit-testable with a
// stand-in subscribe; the real browser wiring lives in the composition root (the page), covered by the
// Playwright suite.
import { test } from "node:test";
import assert from "node:assert/strict";
import { boot } from "../src/index.js";

const VOCAB = {
  prefixes: { hf: "honest-format" },
  attributes: { hf: ["hf-format"] },
  classPrefixes: {},
  values: {},
};
const el = (value) => ({
  attributes: [{ name: "hf-format" }],
  classList: [],
  getAttribute: (name) => (name === "hf-format" ? value : null),
});

test("boot activates once on start and re-activates on each observer event", async () => {
  const byTarget = { root: [el("currency")], swap: [el("date")] };
  const emitted = [];
  const imported = [];
  const initialized = [];
  let observerCb;
  const deps = {
    query: (target) => byTarget[target] ?? [],
    vocabulary: VOCAB,
    importer: async (name) => {
      imported.push(name);
      return { autoInit: (target) => initialized.push(target) };
    },
    loaded: [],
    emit: (_element, config) => emitted.push(config.config.format),
    subscribe: (cb) => {
      observerCb = cb;
    },
  };

  const initial = boot("root", deps);
  const swap = observerCb("swap");
  assert.deepEqual(await initial, ["honest-format"]);
  assert.deepEqual(await swap, ["honest-format"]);
  assert.deepEqual(imported, ["honest-format"]);
  assert.deepEqual(initialized, ["root", "swap"]);
  assert.deepEqual(emitted, ["currency", "date"]); // the observer event re-activated on the swapped subtree
});

test("boot keeps the last loaded names when an observer activation rejects", async () => {
  const vocabulary = {
    ...VOCAB,
    prefixes: { ...VOCAB.prefixes, hc: "honest-components" },
    attributes: { ...VOCAB.attributes, hc: ["hc-widget"] },
  };
  const component = { ...el("menu"), attributes: [{ name: "hc-widget" }] };
  const targets = { root: [el("date")], swap: [component, el("date")] };
  const imports = [];
  const failure = new Error("temporary import failure");
  let observer;
  const initial = boot("root", {
    vocabulary,
    query: (target) => targets[target],
    loaded: ["honest-format"],
    importer: async (name) => {
      imports.push(name);
      if (imports.length === 1) {
        throw failure;
      }
      return {};
    },
    emit: () => {},
    subscribe: (callback) => { observer = callback; },
  });
  await assert.rejects(observer("swap"), (error) => error === failure);
  assert.deepEqual(await initial, ["honest-format"]);
  assert.deepEqual(await observer("swap"), ["honest-components", "honest-format"]);
  assert.deepEqual(await observer("swap"), ["honest-components", "honest-format"]);
  assert.deepEqual(imports, ["honest-components", "honest-components"]);
});
