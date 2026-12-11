// The brace-aware CSS rule splitter behind the namespace scan (honest-components §6.2). Splitting on `{`
// and `}` naively breaks on comments and on braces inside strings (`content: "}"`), which would let a rule
// escape scoping — the exact leak §6.2 exists to prevent — so the walk tracks whether it is inside a
// comment or a string and counts a brace only in code. Each top-level `{...}` becomes one rule with its
// prelude (the text before the brace: a selector list or an at-rule prelude) and its body verbatim; a
// nested block (a rule inside @media) stays inside its parent's body for the scan to recurse into.

// Split CSS text into its top-level rules (§6.2). Returns one {prelude, body} per top-level `{...}`, with
// both slices verbatim so comments and declarations survive untouched. Text outside any rule (a trailing
// comment, whitespace) is not a rule and is dropped. Pure: same CSS text, same rules.
export function splitRules(cssText) {
  const rules = [];
  let mode = "code";
  let depth = 0;
  let braceOpen = -1;
  let ruleStart = 0;
  const code = {
    "/*": () => { mode = "comment"; return true; },
    "'": () => { mode = "single"; },
    '"': () => { mode = "double"; },
    "{": (index) => {
      braceOpen = depth === 0 ? index : braceOpen;
      depth++;
    },
    "}": (index) => {
      depth--;
      for (const close of [index].filter(() => depth === 0)) {
        rules.push({ prelude: cssText.slice(ruleStart, braceOpen), body: cssText.slice(braceOpen + 1, close) });
        ruleStart = close + 1;
      }
    },
  };
  const consume = {
    comment: (char, next) => {
      const closes = char === "*" && next === "/";
      mode = closes ? "code" : mode;
      return closes;
    },
    single: (char) => { mode = char === "'" ? "code" : mode; },
    double: (char) => { mode = char === '"' ? "code" : mode; },
    code: (char, next, index) => code[char === "/" && next === "*" ? "/*" : char]?.(index),
  };
  for (let i = 0; i < cssText.length; i++) {
    // Only a two-character comment delimiter consumes an extra character.
    i += Number(Boolean(consume[mode](cssText[i], cssText[i + 1], i)));
  }
  return rules;
}
