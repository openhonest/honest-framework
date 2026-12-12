import { test } from "node:test";
import assert from "node:assert/strict";
import * as components from "../src/index.js";

const organism = (block, register) => ({
  manifest: { block, tokens: {} },
  css: ".row {color: red}",
  register,
});

test("registerOrganisms scopes styles, invokes registration, and tears down in reverse order", () => {
  assert.equal(typeof components.registerOrganisms, "function");
  const calls = [];
  const host = {
    mountedBlocks: new Set(),
    mountStyle(block, css) {
      calls.push(["style", block, css]);
      return () => calls.push(["remove style", block]);
    },
  };
  const create = (block) => organism(block, (target) => {
    assert.equal(target, host);
    calls.push(["register", block]);
    return () => calls.push(["unregister", block]);
  });
  const mounted = components.registerOrganisms([create("card"), create("panel")], host);
  assert.deepEqual(mounted.tokens, {});
  assert.deepEqual([...host.mountedBlocks], ["card", "panel"]);
  assert.throws(() => components.registerOrganisms([create("extra"), create("card")], host), /BEM block card is already registered/);
  assert.deepEqual([...host.mountedBlocks], ["card", "panel"]);
  mounted.unmount();
  mounted.unmount();
  assert.equal(host.mountedBlocks.size, 0);
  assert.deepEqual(calls, [
    ["style", "card", ".card .row {color: red}"], ["register", "card"],
    ["style", "panel", ".panel .row {color: red}"], ["register", "panel"],
    ["unregister", "panel"], ["remove style", "panel"],
    ["unregister", "card"], ["remove style", "card"],
  ]);
});

test("registerOrganisms validates all declarations before mounting and rolls back a failed registration", () => {
  const { registerOrganisms } = components;
  const good = organism("card", () => () => calls.push("unregister card"));
  const bad = { ...organism("panel", assert.fail), css: ".row { color: var(--panel-color); background: var(--panel-background) }" };
  const untouched = { mountedBlocks: new Set(), mountStyle: assert.fail };
  assert.throws(() => registerOrganisms([good, good], untouched), /BEM block card is already registered/);
  assert.throws(() => registerOrganisms([good, { ...bad, css: ".row { color: var(--panel-color) }" }], untouched), {
    message: "CSS references --panel-color but style.json does not declare it",
  });
  assert.throws(() => registerOrganisms([good, bad], untouched), {
    message: "CSS references --panel-color but style.json does not declare it\n" +
      "CSS references --panel-background but style.json does not declare it",
  });
  const calls = [];
  const failed = new Error("route rejected");
  const host = { mountedBlocks: new Set(), mountStyle: (block) => () => calls.push(`remove ${block}`) };
  assert.throws(() => registerOrganisms([good, organism("panel", () => { throw failed; })], host),
    (error) => error === failed);
  assert.deepEqual(calls, ["remove panel", "unregister card", "remove card"]);
  assert.equal(host.mountedBlocks.size, 0);
});
