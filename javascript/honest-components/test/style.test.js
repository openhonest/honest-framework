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

test("mergeTokenContracts rejects a repeated block even without owned tokens", () => {
  assert.throws(() => mergeTokenContracts([
    { block: "card", tokens: {} },
    { block: "button", tokens: {} },
    { block: "card", tokens: {} },
  ]), /BEM block card is already registered/);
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

test("scopeCss preserves nested selector alternatives and exact BEM classes", () => {
  const css = String.raw`.card-extra, :is(.a, :not([data-x="a,b"])), .escaped\,comma, .card--primary:hover, .card__body, .\63 ard:has(+ .outside) { x: 1 }`;
  assert.equal(scopeCss(css, "card"),
    String.raw`.card .card-extra, .card :is(.a, :not([data-x="a,b"])), .card .escaped\,comma, .card--primary:hover, .card__body, .\63 ard:has(+ .outside) { x: 1 }`);
});

test("scopeCss contains initial sibling combinators and limits deliberate globals", () => {
  assert.equal(scopeCss("body, body.theme .row, :root .row, *:not(.card), .card /* between */ + .outside, .card~.outside, .card > .a + .b, + .outside, ~ .loose { x: 1 }", "card"),
    "body, .card body.theme .row, .card :root .row, .card *:not(.card), .card .card /* between */ + .outside, .card .card~.outside, .card > .a + .b, .card * + .outside, .card * ~ .loose { x: 1 }");
});

test("scopeCss scopes selectors in additional style-rule groups", () => {
  assert.equal(scopeCss("@layer tabs { @scope (.shell) { @starting-style { .row { x: 1 } } } }", "card"),
    "@layer tabs {@scope (.shell) {@starting-style {.card .row { x: 1 }}}}");
});

test("scopeCss preserves statements and handles commented or escaped group preludes", () => {
  assert.equal(scopeCss(String.raw`@import url("a;b.css"); /* header */ @\6D edia screen { .row { x: 1 } }`, "card"),
    String.raw`@import url("a;b.css");/* header */ @\6D edia screen {.card .row { x: 1 }}`);
  assert.equal(scopeCss('@charset "UTF-8";.row { x: 1 }', "card"),
    '@charset "UTF-8";.card .row { x: 1 }');
});

test("a column selector cannot bypass the same leading-compound checks as siblings", () => {
  assert.equal(scopeCss(".card||.outside, || .outside { x: 1 }", "card"),
    ".card .card||.outside, .card * || .outside { x: 1 }");
});

test("scopeCss retains adjacent selector text, uppercase CSS escapes and child anchors", () => {
  assert.equal(scopeCss(".a,.b { x: 1 }", "card"), ".card .a, .card .b { x: 1 }");
  assert.equal(scopeCss(".card>.child + .peer { x: 1 }", "card"), ".card>.child + .peer { x: 1 }");
  const escaped = String.raw`.caf\E9 -card:focus { x: 1 }`;
  assert.equal(scopeCss(escaped, "café-card"), escaped);
});
