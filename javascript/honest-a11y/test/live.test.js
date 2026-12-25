import test from "node:test";
import assert from "node:assert/strict";
import { _no_match_live_priority, _no_match_live_mode, _resolveLiveRegion, patchLiveRegion } from "../src/live.js";

test("patchLiveRegion computes aria-live, aria-atomic, role and handles unknown priority and mode", () => {
  const p = patchLiveRegion('polite', 'status', false);
  assert.equal(p['aria-live'], 'polite');
  assert.equal(p['aria-atomic'], 'false');
  assert.equal(p.role, 'status');
  const f1 = patchLiveRegion("loud", 'status', false);
  assert.equal(f1.code, 'live_priority_invalid');
  assert.equal(f1.message, "patchLiveRegion: expected priority in [polite, assertive, off], received loud");
  const f2 = patchLiveRegion('polite', "gossip", false);
  assert.equal(f2.code, 'live_mode_invalid');
  assert.equal(f2.message, "patchLiveRegion: expected mode in [status, alert, log, none], received gossip");
});

test("patchLiveRegion faults on all unknown priorities and all unknown modes", () => {
  const fp = patchLiveRegion("", "", false);
  assert.equal(fp.code, 'live_priority_invalid');
  assert.ok(fp.message.includes(""));
  const fm = patchLiveRegion('polite', "", false);
  assert.equal(fm.code, 'live_mode_invalid');
  assert.ok(fm.message.includes(""));
});

test("patchLiveRegion computes verbose aria-atomic strings", () => {
  assert.equal(patchLiveRegion('polite', 'status', true)['aria-atomic'], 'true');
  assert.equal(patchLiveRegion('polite', 'status', 0)['aria-atomic'], 'false');
});

test("patchLiveRegion and _resolveLiveRegion compute all ARIA attributes and verbose aria-atomic strings", () => {
  const a = _resolveLiveRegion('assertive', 'alert', true);
  assert.equal(a['aria-live'], 'assertive');
  assert.equal(a['aria-atomic'], 'true');
  assert.equal(a.role, 'alert');
  const b = _resolveLiveRegion('off', 'log', false);
  assert.equal(b['aria-live'], 'off');
  assert.equal(b['aria-atomic'], 'false');
  assert.equal(b.role, 'log');
});
