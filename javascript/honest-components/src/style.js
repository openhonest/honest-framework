// The CSS namespace contract (honest-components §6): the pure core of the styling model. Three functions,
// each a text-in/value-out transform with no DOM and no state, so honest-check and the component runtime
// share the same code and a Python or Ruby port must behave identically.
//
//   - scopeCss (§6.2): rewrite an organism's CSS so every selector it owns is scoped under its BEM block,
//     making "an organism's styles leak onto the rest of the page" structurally impossible.
//   - tokenContractViolations (§6.5): the style.json <-> CSS token bijection, so a token declared but
//     never used, or used but never declared, is caught before the page runs.
//   - mergeTokenContracts (§6.4): collect every component's declared tokens into one contract, failing
//     loudly on a duplicate key so styling never depends on component load order.
//
import { splitRules } from "./rules.js";
import pageTokens from "./page-tokens.json" with { type: "json" };

const PAGE_TOKENS = new Set(pageTokens);
const CSS_ESCAPE = String.raw`\\(?:(?:[0-9a-f]{6}|[0-9a-f]{1,5}(?![0-9a-f]))(?:\r\n|[\t\n\f\r ])?|[^0-9a-f\n\f\r])`;
const CSS_IDENTIFIER = String.raw`(?:[\w\u0080-\uFFFF-]|${CSS_ESCAPE})+`;
const CSS_COMMENT = String.raw`\/\*[\s\S]*?\*\/`;
const CSS_QUOTED = String.raw`"(?:\\[\s\S]|[^"\\])*"|'(?:\\[\s\S]|[^'\\])*'`;
const CSS_TOKENS = new RegExp(String.raw`${CSS_COMMENT}|${CSS_QUOTED}|(${CSS_IDENTIFIER})(?:\((?=(?:\s|${CSS_COMMENT})*(${CSS_IDENTIFIER})))?`, "gi");
const CSS_ESCAPE_PARTS = /\\(?:([0-9a-f]{1,6})(?:\r\n|[\t\n\f\r ])?|([^\n\f\r]))/gi;

// CSS identifiers compare after escapes are decoded. Custom property names remain case-sensitive.
function decodeCssIdentifier(identifier) {
  return identifier.replace(CSS_ESCAPE_PARTS, (_escape, hex, literal) => {
    const point = Number.parseInt(hex, 16);
    const scalar = point > 0 && point <= 0x10ffff && (point < 0xd800 || point > 0xdfff);
    const character = { true: () => String.fromCodePoint(point), false: () => "\uFFFD" };
    return hex === undefined ? literal : character[scalar]();
  });
}

function cssVarReferences(cssText) {
  const matches = [...cssText.matchAll(CSS_TOKENS)];
  return new Set(matches.filter((match) => match[2] !== undefined)
    .filter(([, name]) => decodeCssIdentifier(name).toLowerCase() === "var")
    .map(([, , token]) => decodeCssIdentifier(token))
    .filter((token) => token.startsWith("--")));
}

// The conditional group at-rules whose bodies hold nested style rules. Their preludes are left untouched
// (prefixing `@media (...)` with a class is invalid CSS — this is what §6.2 means by "leave @media alone")
// but the rules inside are still the organism's selectors, so they are scoped; otherwise an author could
// escape scoping by wrapping a rule in @media. Declared as data, not a branch.
const GROUP_AT_RULES = new Set(["@media", "@supports", "@container", "@layer", "@scope", "@starting-style"]);

const SELECTOR_TOKEN = new RegExp(String.raw`${CSS_COMMENT}|${CSS_QUOTED}|${CSS_ESCAPE}|\|\||\s+|.`, "gis");
const SELECTOR_CLASS = new RegExp(String.raw`^\.(${CSS_IDENTIFIER})`, "i");
const AT_RULE = new RegExp(String.raw`^(?:\s|${CSS_COMMENT})*@(${CSS_IDENTIFIER})`, "i");
const SELECTOR_DEPTH = new Map([["(", 1], ["[", 1], [")", -1], ["]", -1]]);
const SIBLING_COMBINATORS = new Set(["+", "~", "||"]);
const GLOBAL_SELECTORS = new Set(["html", "body", "*", ":root"]);

function selectorTokens(selector) {
  const topLevel = [];
  let depth = 0;
  for (const token of selector.matchAll(SELECTOR_TOKEN)) {
    for (const outer of [token].filter(() => depth === 0)) {
      topLevel.push(outer);
    }
    depth += SELECTOR_DEPTH.get(token[0]) ?? 0;
  }
  return topLevel;
}

function splitSelectors(prelude) {
  const selectors = [];
  let start = 0;
  for (const comma of selectorTokens(prelude).filter(([text]) => text === ",")) {
    selectors.push(prelude.slice(start, comma.index).trim());
    start = comma.index + 1;
  }
  selectors.push(prelude.slice(start).trim());
  return selectors;
}

function scopeSelector(selector, block) {
  const topLevel = selectorTokens(selector).map(([text]) => text).filter((text) => !text.startsWith("/*"));
  const edges = topLevel.findIndex((text) => SIBLING_COMBINATORS.has(text) || text === ">" || text.trim() === "");
  const firstEdge = topLevel.slice(edges).find((text) => text.trim() !== "");
  const leadingClass = selector.match(SELECTOR_CLASS);
  const name = leadingClass === null ? "" : decodeCssIdentifier(leadingClass[1]);
  const owned = name === block || name.startsWith(`${block}__`) || name.startsWith(`${block}--`);
  const anchored = owned && !SIBLING_COMBINATORS.has(firstEdge);
  const prefix = SIBLING_COMBINATORS.has(topLevel[0]) ? `.${block} * ` : `.${block} `;
  return { true: selector, false: prefix + selector }[anchored || GLOBAL_SELECTORS.has(selector)];
}

// Scope one organism CSS file under its BEM block (§6.2). Every rule the organism owns has its selectors
// prefixed with `.<block> ` unless the selector is already namespaced or is an intentionally global
// element; group at-rules keep their prelude and have their inner rules scoped by recursion. Declaration
// bodies are copied verbatim, so custom-property declarations and var() references are never touched
// (§6.3). Pure: same CSS text and block, same output. Inter-rule whitespace is normalised.
export function scopeCss(cssText, block) {
  return splitRules(cssText)
    .map((rule) => {
      const lastStatement = selectorTokens(rule.prelude).findLast(([text]) => text === ";");
      const start = lastStatement === undefined ? 0 : lastStatement.index + 1;
      const statements = rule.prelude.slice(0, start);
      const prelude = rule.prelude.slice(start).trim();
      const atRule = prelude.match(AT_RULE);
      const style = {
        true: () => {
          const atName = `@${decodeCssIdentifier(atRule[1]).toLowerCase()}`;
          const body = GROUP_AT_RULES.has(atName) ? scopeCss(rule.body, block) : rule.body;
          return `${prelude} {${body}}`;
        },
        false: () => {
          const selectors = splitSelectors(prelude).map((selector) => scopeSelector(selector, block));
          return `${selectors.join(", ")} {${rule.body}}`;
        },
      };
      return statements + style[atRule !== null]();
    })
    .join("\n");
}

// Match CSS references against the organism's owned tokens and its declared Page dependencies.
export function tokenContractViolations(manifest, cssText) {
  const prefix = `--${manifest.block}-`;
  const owns = (token) => token.startsWith(prefix) && !token.startsWith("--ht-");
  const used = cssVarReferences(cssText);
  const violations = [];
  for (const token of Object.keys(manifest.tokens)) {
    const messages = {
      true: () => used.has(token) ? [] : [`declared token ${token} is never referenced via var() in the CSS`],
      false: () => [`declared token ${token} is not namespaced under ${prefix}`],
    };
    violations.push(...messages[owns(token)]());
  }
  const uses = new Set();
  for (const token of manifest.uses ?? []) {
    const messages = {
      duplicate: () => [`Page use ${token} is declared more than once`],
      foreign: () => [`declared use ${token} is not a canonical Page token`],
      valid: () => used.has(token) ? [] : [`declared Page use ${token} is never referenced via var() in the CSS`],
    };
    const kind = uses.has(token) ? "duplicate" : { true: "valid", false: "foreign" }[PAGE_TOKENS.has(token)];
    violations.push(...messages[kind]());
    uses.add(token);
  }
  for (const token of used) {
    const messages = {
      owned: () => Object.hasOwn(manifest.tokens, token) ? [] : [`CSS references ${token} but style.json does not declare it`],
      page: () => uses.has(token) ? [] : [`CSS references ${token} but style.json uses does not declare it`],
      foreign: () => [`CSS references ${token} which is neither block-owned nor a canonical Page token`],
    };
    const kind = owns(token) ? "owned" : { true: "page", false: "foreign" }[PAGE_TOKENS.has(token)];
    violations.push(...messages[kind]());
  }
  return violations;
}

// Merge every installed component's token contract into one key->description map (§6.4). Because every
// token is block-namespaced, two components declaring the same key is a namespace violation, not two
// values to reconcile. The merge rejects duplicate blocks even when they declare no tokens, and
// names both owners of a duplicate token.
export function mergeTokenContracts(manifests) {
  const merged = {};
  const owner = {};
  const blocks = new Set();
  for (const manifest of manifests) {
    for (const duplicate of [manifest.block].filter((block) => blocks.has(block))) {
      throw new Error(`BEM block ${duplicate} is already registered`);
    }
    blocks.add(manifest.block);
    for (const token of Object.keys(manifest.tokens)) {
      const merge = {
        true: () => { throw new Error(`token ${token} is declared by both ${owner[token]} and ${manifest.block}; every token must be unique across components`); },
        false: () => {
          merged[token] = manifest.tokens[token];
          owner[token] = manifest.block;
        },
      };
      merge[Object.hasOwn(merged, token)]();
    }
  }
  return merged;
}
