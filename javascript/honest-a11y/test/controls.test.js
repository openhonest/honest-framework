import test from "node:test";
import assert from "node:assert/strict";
import { _no_match_pressed, _buildInformativeImage, patchImageA11y, patchButtonA11y, patchFieldA11y } from "../src/controls.js";

test("patchImageA11y computes alt and aria-describedby or faults on empty alt", () => {
  const r1 = patchImageA11y("A dog", false, "caption");
  assert.equal(r1.alt, "A dog");
  assert.equal(r1["aria-describedby"], "caption");
  const f = patchImageA11y(" ", false, "");
  assert.equal(f.code, "missing_alt");
  assert.ok(f.message.includes("empty"));
});

test("patchImageA11y emits decorative presentation", () => {
  const p = patchImageA11y("deco", true, "ignored");
  assert.equal(p.alt, "");
  assert.equal(p["aria-hidden"], "true");
  assert.equal(p.role, "presentation");
});

test("patchButtonA11y maps all pressed states, busy, and nativeButton", () => {
  const r = patchButtonA11y("mixed", true, false);
  assert.equal(r["aria-pressed"], "mixed");
  assert.equal(r["aria-busy"], "true");
  assert.equal(r["aria-disabled"], "true");
  assert.equal(r.role, "button");
  assert.equal(r.tabindex, "0");
  assert.equal(patchButtonA11y("none", false, true).role, "");
  assert.equal(patchButtonA11y("none", false, true).tabindex, "");
});

test("patchButtonA11y faults unknown pressed state", () => {
  const f = patchButtonA11y("invert", false, false);
  assert.equal(f.code, "pressed_invalid");
  assert.ok(f.message.includes("invert"));
  assert.ok(f.message.includes(", "));
});

test("patchFieldA11y maps required, invalid, describedBy, errorId, and computes charCountText", () => {
  const r = patchFieldA11y(true, false, "help", "", 5, 10);
  assert.equal(r["aria-required"], "true");
  assert.equal(r["aria-invalid"], "false");
  assert.equal(r["aria-describedby"], "help");
  assert.equal(r["aria-errormessage"], "");
  assert.equal(r.charCountText, "5 of 10 characters");
  assert.equal(patchFieldA11y(false, true, "", "err1", 0, 0).charCountText, "");
});

test("patchImageA11y faults on empty alt text", () => {
  const f = patchImageA11y(" ", false, "");
  assert.equal(f.code, "missing_alt");
  assert.ok(f.message.includes("empty"));
});

test("patchFieldA11y computes charCountText when maxLen > 0", () => {
  const r = patchFieldA11y(false, false, "", "", 5, 10);
  assert.equal(r.charCountText, "5 of 10 characters");
  assert.equal(patchFieldA11y(false, false, "", "", 0, 1).charCountText, "0 of 1 characters");
});

test("patchButtonA11y emits all pressed states, busy, and nativeButton mappings", () => {
  const r = patchButtonA11y("mixed", true, false);
  assert.equal(r["aria-pressed"], "mixed");
  assert.equal(r["aria-busy"], "true");
  assert.equal(r["aria-disabled"], "true");
  assert.equal(r.role, "button");
  assert.equal(r.tabindex, "0");
  assert.equal(patchButtonA11y("none", false, true).role, "");
  assert.equal(patchButtonA11y("none", false, true).tabindex, "");
});

test("patchButtonA11y faults unknown pressed state with verbose message", () => {
  const f = patchButtonA11y("invert", false, false);
  assert.equal(f.code, "pressed_invalid");
  assert.ok(f.message.includes("invert"));
  assert.ok(f.message.includes(", "));
});

test("patchFieldA11y emits all required, invalid, and charCountText states", () => {
  const r = patchFieldA11y(true, true, "help", "err", 7, 10);
  assert.equal(r["aria-required"], "true");
  assert.equal(r["aria-invalid"], "true");
  assert.equal(r["aria-describedby"], "help");
  assert.equal(r["aria-errormessage"], "err");
  assert.equal(r.charCountText, "7 of 10 characters");
});

test("patchButtonA11y computes all pressed states, busy, and nativeButton", () => {
  const a = patchButtonA11y("true", true, false);
  assert.equal(a["aria-pressed"], "true");
  assert.equal(a["aria-busy"], "true");
  assert.equal(a["aria-disabled"], "true");
  assert.equal(a.role, "button");
  assert.equal(a.tabindex, "0");
  const b = patchButtonA11y("false", false, true);
  assert.equal(b["aria-pressed"], "false");
  assert.equal(b["aria-busy"], "false");
  assert.equal(b["aria-disabled"], "false");
  assert.equal(b.role, "");
  assert.equal(b.tabindex, "");
});

test("patchImageA11y faults on zero-length alt text", () => {
  const f = patchImageA11y("", false, "ignore");
  assert.equal(f.code, "missing_alt");
  assert.ok(f.message.includes("empty"));
});

test("patchButtonA11y faults unknown pressed state with verbose message", () => {
  const f = patchButtonA11y("invert", false, false);
  assert.equal(f.code, "pressed_invalid");
  assert.ok(f.message.includes("invert"));
  assert.ok(f.message.includes(", "));
  assert.ok(f.message.includes("true"));
  assert.ok(f.message.includes("false"));
  assert.ok(f.message.includes("mixed"));
  assert.ok(f.message.includes("none"));
});

test("patchFieldA11y emits 'true'/'false' strings for required and invalid", () => {
  const r = patchFieldA11y(true, false, "", "", 0, 0);
  assert.equal(r["aria-required"], "true");
  assert.equal(r["aria-invalid"], "false");
  const i = patchFieldA11y(false, true, "", "", 0, 0);
  assert.equal(i["aria-required"], "false");
  assert.equal(i["aria-invalid"], "true");
});

test("patchImageA11y faults on zero-length alt text", () => {
  const f = patchImageA11y("", false, "");
  assert.equal(f.code, "missing_alt");
  assert.ok(f.message.includes("empty"));
});

test("patchButtonA11y faults unknown pressed state with exact message", () => {
  const f = patchButtonA11y("invert", false, false);
  assert.equal(f.code, "pressed_invalid");
  assert.equal(f.message, "patchButtonA11y: expected pressed in [true, false, mixed, none], received invert");
});

test("patchFieldA11y maps all required, invalid, and emits empty charCountText when maxLen <= 0", () => {
  const r = patchFieldA11y(true, false, "help", "", 5, 0);
  assert.equal(r["aria-required"], "true");
  assert.equal(r["aria-invalid"], "false");
  assert.equal(r["aria-describedby"], "help");
  assert.equal(r.charCountText, "");
});

test("patchImageA11y computes alt and aria-describedby on 1-character alt", () => {
  const r = patchImageA11y('x', false, '');
  assert.deepEqual(r, { alt: 'x', 'aria-describedby': '' });
});
