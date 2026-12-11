// The CSS namespace contract (honest-components §6, style.js). scopeCss scopes an organism's own selectors
// under its BEM block while leaving already-namespaced, global, and group at-rule preludes alone;
// tokenContractViolations enforces the style.json <-> CSS token bijection; mergeTokenContracts collects
// every component's tokens and fails loudly on a duplicate. All three are pure text/value transforms.
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { scopeCss, tokenContractViolations, mergeTokenContracts } from "../src/index.js";

test("scopeCss prefixes an unnamespaced selector with the block", () => {
  assert.equal(scopeCss(".row { color: red }", "data-table"), ".data-table .row { color: red }");
});

test("scopeCss leaves an already-namespaced selector untouched", () => {
  assert.equal(scopeCss(".data-table__row { x: 1 }", "data-table"), ".data-table__row { x: 1 }");
});

test("scopeCss leaves the global element, universal, and :root selectors untouched", () => {
  assert.equal(scopeCss("html { x: 1 }", "data-table"), "html { x: 1 }");
  assert.equal(scopeCss("* { x: 1 }", "data-table"), "* { x: 1 }");
  assert.equal(scopeCss(":root { x: 1 }", "data-table"), ":root { x: 1 }");
});

test("scopeCss scopes a non-global element selector and every selector in a comma list", () => {
  assert.equal(scopeCss("div, .row { x: 1 }", "data-table"), ".data-table div, .data-table .row { x: 1 }");
});

test("scopeCss keeps a group at-rule prelude but scopes the rules inside it", () => {
  assert.equal(scopeCss("@media screen { .row { x: 1 } }", "data-table"), "@media screen {.data-table .row { x: 1 }}");
});

test("scopeCss scopes the rules inside @supports and @container, like @media", () => {
  assert.equal(scopeCss("@supports (display: grid) { .row { x: 1 } }", "data-table"), "@supports (display: grid) {.data-table .row { x: 1 }}");
  assert.equal(scopeCss("@container (min-width: 1px) { .row { x: 1 } }", "data-table"), "@container (min-width: 1px) {.data-table .row { x: 1 }}");
});

test("scopeCss leaves a non-group at-rule body verbatim", () => {
  assert.equal(scopeCss("@font-face { font-family: x }", "data-table"), "@font-face { font-family: x }");
});

test("scopeCss joins scoped rules on newlines", () => {
  assert.equal(scopeCss(".a { x: 1 } .b { y: 2 }", "data-table"), ".data-table .a { x: 1 }\n.data-table .b { y: 2 }");
});

test("tokenContractViolations reports a clean organism as having no violations", () => {
  const manifest = { block: "button", tokens: { "--button-height": "Control height" } };
  assert.deepEqual(tokenContractViolations(manifest, "a { height: var(--button-height) }"), []);
});

test("tokenContractViolations catches non-namespaced, unused, and undeclared tokens, exempting shared tokens", () => {
  const manifest = {
    block: "data-table",
    tokens: { "--data-table-bg": "d", "--wrong": "d2", "--data-table-unused": "d3" },
    uses: ["--ht-space-md"],
  };
  const css = "a { color: var(--data-table-bg); margin: var(--ht-space-md); background: var(--data-table-extra) }";
  assert.deepEqual(tokenContractViolations(manifest, css), [
    "declared token --wrong is not namespaced under --data-table-",
    "declared token --data-table-unused is never referenced via var() in the CSS",
    "CSS references --data-table-extra but style.json does not declare it",
  ]);
});

test("mergeTokenContracts merges distinct component tokens into one contract", () => {
  const manifests = [
    { block: "button", tokens: { "--button-height": "h" } },
    { block: "data-table", tokens: { "--data-table-bg": "b" } },
  ];
  assert.deepEqual(mergeTokenContracts(manifests), { "--button-height": "h", "--data-table-bg": "b" });
});

test("mergeTokenContracts fails loudly, naming both owners, when two components declare the same token", () => {
  const manifests = [
    { block: "button", tokens: { "--shared-x": "a" } },
    { block: "switch", tokens: { "--shared-x": "b" } },
  ];
  assert.throws(() => mergeTokenContracts(manifests), /--shared-x is declared by both button and switch/);
});

test("Page's canonical set matches the real stylesheet and validates an organism's declared uses", () => {
  const tokens = JSON.parse(readFileSync(new URL("../src/page-tokens.json", import.meta.url), "utf8"));
  const css = readFileSync(new URL("fixtures/page-theme.css", import.meta.url), "utf8");
  const names = [...css.matchAll(/^  (--ht-[\w-]+):/gm)].map((match) => match[1]);
  assert.equal(tokens.length, 31);
  assert.equal(new Set(tokens).size, tokens.length);
  assert.deepEqual([...tokens].sort(), names.sort());
  assert.deepEqual(tokenContractViolations({ block: "card", tokens: {}, uses: tokens },
    `.card { ${tokens.map((token) => `padding: var(${token});`).join(" ")} }`), []);
});

test("tokenContractViolations rejects typo, missing, foreign, duplicate and unused Page uses", () => {
  const manifest = { block: "card", tokens: {}, uses: ["--ht-space-md", "--ht-space-md", "--ht-space-mdd", "--other-color", "--ht-space-xs"] };
  const css = ".card { padding: var(--ht-space-md); margin: var(--ht-space-lg); color: var(--other-color); background: var(--ht-space-mdd); }";
  assert.deepEqual(tokenContractViolations(manifest, css), [
    "Page use --ht-space-md is declared more than once",
    "declared use --ht-space-mdd is not a canonical Page token",
    "declared use --other-color is not a canonical Page token",
    "declared Page use --ht-space-xs is never referenced via var() in the CSS",
    "CSS references --ht-space-lg but style.json uses does not declare it",
    "CSS references --other-color which is neither block-owned nor a canonical Page token",
    "CSS references --ht-space-mdd which is neither block-owned nor a canonical Page token",
  ]);
});

test("tokenContractViolations reads nested fallbacks and ignores CSS strings and comments", () => {
  const manifest = { block: "card", tokens: { "--card-bg": "Card background" }, uses: ["--ht-color-bg-primary"] };
  const css = `.card { /* var(--comment) */ content: "var(--quoted)"; font-family: var; invalid: var(plain); background: VAR(/* gap */ --card-bg, var(--ht-color-bg-primary)); }`;
  assert.deepEqual(tokenContractViolations(manifest, css), []);
});

test("mergeTokenContracts allows distinct owners to share Page uses without merging them", () => {
  const uses = ["--ht-space-md"];
  assert.deepEqual(mergeTokenContracts([
    { block: "a", tokens: { "--a-gap": "a" }, uses },
    { block: "b", tokens: { "--b-gap": "b" }, uses },
  ]), { "--a-gap": "a", "--b-gap": "b" });
});

test("a block named ht cannot claim the reserved Page namespace", () => {
  assert.deepEqual(tokenContractViolations({
    block: "ht",
    tokens: { "--ht-space-md": "A Page token" },
    uses: ["--ht-space-md"],
  }, ".ht { padding: var(--ht-space-md) }"), [
    "declared token --ht-space-md is not namespaced under --ht-",
  ]);
});

test("CSS escapes identify the same exact Page or owned token", () => {
  const manifest = { block: "card", tokens: { "--card-bg": "Background" }, uses: ["--ht-space-md"] };
  const css = String.raw`.card { color: v\61 r(--card\-bg); padding: calc(VAR(--\68 t-space-md)); }`;
  assert.deepEqual(tokenContractViolations(manifest, css), []);
});

test("escaped invalid CSS scalars cannot masquerade as canonical tokens", () => {
  const manifest = { block: "card", tokens: {}, uses: ["--ht-space-md"] };
  const css = String.raw`.card { x: var(--ht-space-md\0); y: var(--ht-space-md\110000); z: var(--ht-space-md\d800); w: var(--ht-space-md\e000); a: var(--ht-space-md\1); b: var(--ht-space-md\10ffff); c: var(--ht-space-md\d7ff); d: var(--ht-space-md\dfff); }`;
  assert.deepEqual(tokenContractViolations(manifest, css), [
    "declared Page use --ht-space-md is never referenced via var() in the CSS",
    "CSS references --ht-space-md\uFFFD which is neither block-owned nor a canonical Page token",
    "CSS references --ht-space-md\uE000 which is neither block-owned nor a canonical Page token",
    "CSS references --ht-space-md\u0001 which is neither block-owned nor a canonical Page token",
    "CSS references --ht-space-md\u{10FFFF} which is neither block-owned nor a canonical Page token",
    "CSS references --ht-space-md\uD7FF which is neither block-owned nor a canonical Page token",
  ]);
});
