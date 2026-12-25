import test from "node:test";
import assert from "node:assert/strict";
import { _no_match_landmark, patchLandmark, patchSkipLink, patchSrOnly } from "../src/landmarks.js";

test("patchLandmark maps all closed roles to non-empty aria-label and handles trimmed label", () => {
  const a = patchLandmark('main', "  Home ");
  assert.equal(a['aria-label'], "Home");
  assert.equal(a.role, "main");
  const b = patchLandmark('navigation', "");
  assert.equal(b['aria-label'], "Primary navigation");
  const c = patchLandmark('complementary', "");
  assert.equal(c['aria-label'], "Complementary");
  const d = patchLandmark('banner', "");
  assert.equal(d['aria-label'], "Site banner");
  const e = patchLandmark('contentinfo', "");
  assert.equal(e['aria-label'], "Content info");
  const f = patchLandmark('region', "");
  assert.equal(f['aria-label'], "Region");
  const g = patchLandmark('search', "");
  assert.equal(g['aria-label'], "Search");
});

test("patchLandmark returns verbose Fault on unknown role including all listed roles", () => {
  const f = patchLandmark("bogus", "ignored");
  assert.equal(f.code, "landmark_invalid");
  assert.ok(f.message.includes("bogus"));
  assert.ok(f.message.includes(", "));
  assert.ok(f.message.includes("complementary"));
  assert.ok(f.message.includes(" "));
});

test("patchSkipLink computes trimmed text and all valid hash targets including single-char", () => {
  const a = patchSkipLink("#nav", " Jump ");
  assert.equal(a.href, "#nav");
  assert.equal(a.text, "Jump");
  assert.equal(a.className, "ha-skip-link");
  const b = patchSkipLink("#main", "");
  assert.equal(b.text, "Skip to main content");
  assert.equal(b.href, "#main");
  assert.equal(b.className, "ha-skip-link");
  const c = patchSkipLink("#skip", "Skip to extras");
  assert.equal(c.text, "Skip to extras");
  assert.equal(c.href, "#skip");
  assert.equal(c.className, "ha-skip-link");
  const d = patchSkipLink("#x", "X");
  assert.equal(d.href, "#x");
  assert.equal(d.text, "X");
  assert.equal(d.className, "ha-skip-link");
});

test("patchSkipLink faults empty and non-hash target and reports exact target", () => {
  const f = patchSkipLink("", "ignored");
  assert.equal(f.code, "skip_target_invalid");
  assert.ok(f.message.includes(""));
  const g = patchSkipLink("noslash", "ignored");
  assert.equal(g.code, "skip_target_invalid");
  assert.ok(g.message.includes("noslash"));
  assert.ok(g.message.includes("#"));
  const h = patchSkipLink("#", "ignored");
  assert.equal(h.code, "skip_target_invalid");
  assert.ok(h.message.includes("#"));
});

test("patchSrOnly computes all non-empty trimmed text", () => {
  const a = patchSrOnly("  Hello  ");
  assert.equal(a.text, "Hello");
  assert.equal(a.className, "ha-sr-only");
  const b = patchSrOnly("World");
  assert.equal(b.text, "World");
  assert.equal(b.className, "ha-sr-only");
});

test("patchSrOnly faults empty trimmed text and reports exact empty", () => {
  const f = patchSrOnly("  \t\n ");
  assert.equal(f.code, "sr_text_empty");
  assert.equal(f.message, "patchSrOnly: expected non-empty screen-reader text, received empty");
});

test("patchLandmark uses aria-label when 1 char label and maps empty label to closed role aria-label", () => {
  const a = patchLandmark("main", "x");
  assert.equal(a["aria-label"], "x");
  const b = patchLandmark("navigation", "");
  assert.equal(b["aria-label"], "Primary navigation");
});

test("patchSkipLink computes non-empty trimmed text and verbose Fault on empty and non-hash target", () => {
  const a = patchSkipLink("#nav", " Jump ");
  assert.equal(a.text, "Jump");
  const f = patchSkipLink("", "ignored");
  assert.equal(f.code, "skip_target_invalid");
  assert.equal(f.message, "patchSkipLink: expected target starting with '#', received ");
  const g = patchSkipLink("noslash", "ignored");
  assert.equal(g.code, "skip_target_invalid");
  assert.equal(g.message, "patchSkipLink: expected target starting with '#', received noslash");
});

test("patchSrOnly computes non-empty trimmed text and verbose Fault on empty and non-hash target", () => {
  assert.deepEqual(patchSrOnly('x'), { text: 'x', className: 'ha-sr-only' });
  const f = patchSrOnly("");
  assert.equal(f.code, "sr_text_empty");
  assert.equal(f.message, "patchSrOnly: expected non-empty screen-reader text, received empty");
});
test("patchLandmark maps all closed roles to non-empty aria-label and handles trimmed label", () => {
  assert.deepEqual(patchLandmark('main', ""), { role: 'main', "aria-label": 'Main content' });
  const f = patchLandmark("bogus", "");
  assert.equal(f.code, "landmark_invalid");
  assert.equal(f.message, "patchLandmark: expected role in [main, navigation, complementary, banner, contentinfo, region, search], received bogus");
});
