import test from "node:test";
import assert from "node:assert/strict";
import { _no_match_tag, _auditLinkName, auditElementA11y } from "../src/audit.js";

test("auditElementA11y knows all tags and verbose details", () => {
  const img = auditElementA11y('img', { alt: "pikachu" });
  assert.equal(img.valid, true);
  assert.equal(img.severity, "none");
  assert.ok(img.detail.includes("accessible"));
  const input = auditElementA11y('input', { label: "email" });
  assert.equal(input.valid, true);
  assert.ok(input.detail.includes("accessible"));
  const button = auditElementA11y('button', { text: "save" });
  assert.equal(button.valid, true);
  assert.ok(button.detail.includes("accessible"));
  const a = auditElementA11y('a', { href: "#home", text: "home" });
  assert.equal(a.valid, true);
  assert.ok(a.detail.includes("accessible"));
});

test("auditElementA11y faults unknown tag and verbose details", () => {
  const bad = auditElementA11y("sparkle", {});
  assert.equal(bad.code, "tag_invalid");
  assert.ok(bad.message.includes("sparkle"));
  assert.ok(bad.message.includes(", "));
});

test("auditElementA11y faults img with empty alt and non-decorative, input with empty label and ariaLabel, button with empty text and ariaLabel, and a with empty href", () => {
  const f1 = auditElementA11y("img", { decorative: false, alt: " " });
  assert.equal(f1.code, "img_missing_alt");
  const f2 = auditElementA11y("input", { label: " ", ariaLabel: " " });
  assert.equal(f2.code, "input_unlabeled");
  const f3 = auditElementA11y("button", { text: " ", ariaLabel: " " });
  assert.equal(f3.code, "button_unnamed");
  const f4 = auditElementA11y("a", { href: " ", text: " ", ariaLabel: " " });
  assert.equal(f4.code, "link_missing_href");
});

test("auditElementA11y reports verbose faults when all text and ariaLabel are missing", () => {
  const f1 = auditElementA11y("img", { decorative: false, alt: " " });
  assert.ok(f1.detail.includes("alt text"));
  const f2 = auditElementA11y("input", { label: " ", ariaLabel: " " });
  assert.ok(f2.detail.includes("label"));
  assert.ok(f2.detail.includes("ariaLabel"));
  const f3 = auditElementA11y("button", { text: " ", ariaLabel: " " });
  assert.ok(f3.detail.includes("text"));
  assert.ok(f3.detail.includes("ariaLabel"));
  const f4 = auditElementA11y("a", { href: "#home", text: " ", ariaLabel: " " });
  assert.ok(f4.detail.includes("text"));
  assert.ok(f4.detail.includes("ariaLabel"));
});

test("auditElementA11y faults a when href is non-empty but both text and ariaLabel are missing", () => {
  const f = auditElementA11y("a", { href: "#home", text: " ", ariaLabel: " " });
  assert.equal(f.code, "link_unnamed");
  assert.ok(f.detail.includes("text"));
  assert.ok(f.detail.includes("ariaLabel"));
});

test("auditElementA11y handles img with decorative true and input, button, a with non-empty text or ariaLabel", () => {
  const p = auditElementA11y("img", { decorative: true });
  assert.equal(p.valid, true);
  const q = auditElementA11y("input", { label: "username" });
  assert.equal(q.valid, true);
  const r = auditElementA11y("button", { ariaLabel: "close" });
  assert.equal(r.valid, true);
  const s = auditElementA11y("a", { href: "#home", text: "home" });
  assert.equal(s.valid, true);
});

test("auditElementA11y faults img when both alt and decorative are missing and reports verbose detail", () => {
  const f = auditElementA11y("img", { decorative: false, alt: " " });
  assert.equal(f.code, "img_missing_alt");
  assert.ok(f.detail.includes("alt text"));
  assert.ok(f.detail.includes("decorative"));
});

test("auditElementA11y knows img is accessible when decorative is true OR non-empty alt", () => {
  assert.deepEqual(auditElementA11y("img", { decorative: true }), { valid: true, severity: 'none', code: 'ok', detail: 'img accessible' });
  assert.deepEqual(auditElementA11y("img", { decorative: false, alt: "pikachu" }), { valid: true, severity: 'none', code: 'ok', detail: 'img accessible' });
});

test("auditElementA11y faults input when both label and ariaLabel are missing and reports verbose detail", () => {
  const f = auditElementA11y("input", { label: " ", ariaLabel: " " });
  assert.equal(f.code, "input_unlabeled");
  assert.ok(f.detail.includes("label"));
  assert.ok(f.detail.includes("ariaLabel"));
});

test("auditElementA11y knows input is accessible when non-empty label OR ariaLabel", () => {
  assert.deepEqual(auditElementA11y("input", { label: "username", ariaLabel: "" }), { valid: true, severity: 'none', code: 'ok', detail: 'input accessible' });
  assert.deepEqual(auditElementA11y("input", { label: "", ariaLabel: "search" }), { valid: true, severity: 'none', code: 'ok', detail: 'input accessible' });
});

test("auditElementA11y faults button when both text and ariaLabel are missing and reports verbose detail", () => {
  const f = auditElementA11y("button", { text: " ", ariaLabel: " " });
  assert.equal(f.code, "button_unnamed");
  assert.ok(f.detail.includes("text"));
  assert.ok(f.detail.includes("ariaLabel"));
});

test("auditElementA11y knows button is accessible when non-empty text OR ariaLabel", () => {
  assert.deepEqual(auditElementA11y("button", { text: "save", ariaLabel: "" }), { valid: true, severity: 'none', code: 'ok', detail: 'button accessible' });
  assert.deepEqual(auditElementA11y("button", { text: "", ariaLabel: "close" }), { valid: true, severity: 'none', code: 'ok', detail: 'button accessible' });
});

test("auditElementA11y faults a when href is empty AND both text and ariaLabel are missing and reports verbose detail", () => {
  const f1 = auditElementA11y("a", { href: "", text: " ", ariaLabel: " " });
  assert.equal(f1.code, "link_missing_href");
  assert.ok(f1.detail.includes("href"));
  const f2 = auditElementA11y("a", { href: "#home", text: " ", ariaLabel: " " });
  assert.equal(f2.code, "link_unnamed");
  assert.ok(f2.detail.includes("text"));
  assert.ok(f2.detail.includes("ariaLabel"));
});

test("auditElementA11y knows a is accessible when non-empty href AND non-empty text OR ariaLabel", () => {
  assert.deepEqual(auditElementA11y("a", { href: "#home", text: "home", ariaLabel: "" }), { valid: true, severity: 'none', code: 'ok', detail: 'a accessible' });
  assert.deepEqual(auditElementA11y("a", { href: "#skip", text: "", ariaLabel: "skip to main" }), { valid: true, severity: 'none', code: 'ok', detail: 'a accessible' });
});

test("auditElementA11y faults unknown tag and reports verbose detail listing all known tags", () => {
  const f = auditElementA11y("sparkle", {});
  assert.equal(f.code, "tag_invalid");
  assert.ok(f.message.includes("sparkle"));
  assert.ok(f.message.includes(", "));
  assert.ok(f.message.includes("img"));
  assert.ok(f.message.includes("input"));
  assert.ok(f.message.includes("button"));
  assert.ok(f.message.includes("a"));
});

test("auditElementA11y knows img is accessible when decorative is true OR non-empty alt and faults when both are missing", () => {
  assert.deepEqual(auditElementA11y("img", { decorative: true, alt: "" }), { valid: true, severity: 'none', code: 'ok', detail: 'img accessible' });
  assert.deepEqual(auditElementA11y("img", { decorative: false, alt: "pikachu" }), { valid: true, severity: 'none', code: 'ok', detail: 'img accessible' });
  assert.deepEqual(auditElementA11y("img", { decorative: false, alt: " " }), { valid: false, severity: 'error', code: 'img_missing_alt', detail: 'img element requires alt text or decorative flag' });
});

test("auditElementA11y knows input is accessible when non-empty label OR ariaLabel and faults when both are missing", () => {
  assert.deepEqual(auditElementA11y("input", { label: "username", ariaLabel: "" }), { valid: true, severity: 'none', code: 'ok', detail: 'input accessible' });
  assert.deepEqual(auditElementA11y("input", { label: "", ariaLabel: "search" }), { valid: true, severity: 'none', code: 'ok', detail: 'input accessible' });
  assert.deepEqual(auditElementA11y("input", { label: " ", ariaLabel: " " }), { valid: false, severity: 'error', code: 'input_unlabeled', detail: 'input element requires label or ariaLabel' });
});

test("auditElementA11y knows button is accessible when non-empty text OR ariaLabel and faults when both are missing", () => {
  assert.deepEqual(auditElementA11y("button", { text: "save", ariaLabel: "" }), { valid: true, severity: 'none', code: 'ok', detail: 'button accessible' });
  assert.deepEqual(auditElementA11y("button", { text: "", ariaLabel: "close" }), { valid: true, severity: 'none', code: 'ok', detail: 'button accessible' });
  assert.deepEqual(auditElementA11y("button", { text: " ", ariaLabel: " " }), { valid: false, severity: 'error', code: 'button_unnamed', detail: 'button element requires text or ariaLabel' });
});

test("auditElementA11y knows a is accessible when non-empty href AND non-empty text OR ariaLabel and faults empty href OR both text and ariaLabel missing", () => {
  assert.deepEqual(auditElementA11y("a", { href: "#home", text: "home", ariaLabel: "" }), { valid: true, severity: 'none', code: 'ok', detail: 'a accessible' });
  assert.deepEqual(auditElementA11y("a", { href: "#skip", text: "", ariaLabel: "skip to main" }), { valid: true, severity: 'none', code: 'ok', detail: 'a accessible' });
  assert.deepEqual(auditElementA11y("a", { href: "", text: "home", ariaLabel: "home" }), { valid: false, severity: 'error', code: 'link_missing_href', detail: 'a element requires non-empty href' });
  assert.deepEqual(auditElementA11y("a", { href: "#home", text: " ", ariaLabel: " " }), { valid: false, severity: 'error', code: 'link_unnamed', detail: 'a element requires text or ariaLabel' });
});

test("auditElementA11y faults unknown tag and reports verbose detail listing all known tags", () => {
  const f = auditElementA11y("sparkle", {});
  assert.equal(f.code, "tag_invalid");
  assert.ok(f.message.includes("sparkle"));
  assert.ok(f.message.includes(", "));
  assert.ok(f.message.includes("img"));
  assert.ok(f.message.includes("input"));
  assert.ok(f.message.includes("button"));
  assert.ok(f.message.includes("a"));
});

test("auditElementA11y knows img is accessible when alt has 1 char and faults when both decorative and alt are missing", () => {
  const r = auditElementA11y("img", { decorative: false, alt: "x" });
  assert.equal(r.valid, true);
  assert.equal(r.severity, "none");
  assert.equal(r.code, "ok");
  assert.ok(r.detail.includes("accessible"));
  const f = auditElementA11y("img", { decorative: false, alt: " " });
  assert.equal(f.code, "img_missing_alt");
  assert.ok(f.detail.includes("alt text"));
  assert.ok(f.detail.includes("decorative"));
});

test("auditElementA11y knows input is accessible when label or ariaLabel has 1 char", () => {
  const a = auditElementA11y("input", { label: "x", ariaLabel: "" });
  assert.equal(a.valid, true);
  assert.equal(a.severity, "none");
  assert.equal(a.code, "ok");
  assert.ok(a.detail.includes("accessible"));
  const b = auditElementA11y("input", { label: "", ariaLabel: "x" });
  assert.equal(b.valid, true);
  assert.equal(b.severity, "none");
  assert.equal(b.code, "ok");
  assert.ok(b.detail.includes("accessible"));
});

test("auditElementA11y knows button is accessible when text or ariaLabel has 1 char", () => {
  const c = auditElementA11y("button", { text: "x", ariaLabel: "" });
  assert.equal(c.valid, true);
  assert.equal(c.severity, "none");
  assert.equal(c.code, "ok");
  assert.ok(c.detail.includes("accessible"));
  const d = auditElementA11y("button", { text: "", ariaLabel: "x" });
  assert.equal(d.valid, true);
  assert.equal(d.severity, "none");
  assert.equal(d.code, "ok");
  assert.ok(d.detail.includes("accessible"));
});

test("auditElementA11y knows a is accessible when href has 1 char and text or ariaLabel has 1 char", () => {
  const e = auditElementA11y("a", { href: "#", text: "x", ariaLabel: "" });
  assert.equal(e.valid, true);
  assert.equal(e.severity, "none");
  assert.equal(e.code, "ok");
  assert.ok(e.detail.includes("accessible"));
  const f = auditElementA11y("a", { href: "#", text: "", ariaLabel: "x" });
  assert.equal(f.valid, true);
  assert.equal(f.severity, "none");
  assert.equal(f.code, "ok");
  assert.ok(f.detail.includes("accessible"));
});

test("auditElementA11y faults unknown tag and reports verbose detail listing all known tags", () => {
  const f = auditElementA11y("span", {});
  assert.equal(f.code, "tag_invalid");
  assert.equal(f.message, "auditElementA11y: expected tag in [img, input, button, a], received span");
});
