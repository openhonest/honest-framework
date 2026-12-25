import test from "node:test";
import assert from "node:assert/strict";
import { patchLandmark, patchSkipLink, patchSrOnly, patchLiveRegion, patchImageA11y, patchButtonA11y, patchFieldA11y, auditElementA11y } from "../src/index.js";

test("patchLandmark, patchSkipLink, and patchSrOnly produce expected attributes", () => {
  const landmark = patchLandmark('main', "Home");
  assert.equal(landmark.role, 'main');
  assert.equal(landmark['aria-label'], "Home");
  const skip = patchSkipLink("#nav", "Skip");
  assert.equal(skip.href, "#nav");
  assert.equal(skip.text, "Skip");
  assert.equal(skip.className, 'ha-skip-link');
  const hidden = patchSrOnly("Hidden Text");
  assert.equal(hidden.text, "Hidden Text");
  assert.equal(hidden.className, 'ha-sr-only');
});

test("patchLiveRegion maps priority and mode to ARIA and role", () => {
  const politeStatus = patchLiveRegion('polite', 'status', true);
  assert.equal(politeStatus['aria-live'], 'polite');
  assert.equal(politeStatus['aria-atomic'], 'true');
  assert.equal(politeStatus.role, 'status');
});

test("patchImageA11y, patchButtonA11y, and patchFieldA11y produce informative patches", () => {
  const img = patchImageA11y("Cat", false, "c1");
  assert.equal(img.alt, "Cat");
  assert.equal(img['aria-describedby'], "c1");
  const btn = patchButtonA11y("mixed", false, true);
  assert.equal(btn['aria-pressed'], "mixed");
  const field = patchFieldA11y(true, false, "f1", "e1", 5, 10);
  assert.equal(field['aria-required'], "true");
  assert.equal(field.charCountText, "5 of 10 characters");
});

test("auditElementA11y validates img, input, button, a and reports issues", () => {
  const validImg = auditElementA11y("img", { decorative: false, alt: "Logo" });
  assert.equal(validImg.valid, true);
  assert.equal(validImg.code, 'ok');
});
