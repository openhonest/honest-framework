// honest-boot: read a declared attribute into the config handed to its module (spec §4, step 3). The
// client's parse-and-dispatch — what the framework spec calls the bootloader's "classify" (glossary:
// classify, sense 2) — matching the declared tokens against the vocabulary. It merges the notations
// (JSON overriding verbose) into one config; a resolved element with nothing to parse yields null, so
// no empty classify is emitted. Not honest-type's recognition of untrusted input (a server concern).
import { resolvePrefix } from "./scan.js";
import { parseVerbose, parseColon, parseClass, parseMagic, parseJson } from "./notation.js";

export function readConfig(element, vocabulary) {
  const prefix = resolvePrefix(element, vocabulary);
  const byPrefix = {
    false: () => null,
    true: () => {
      // Verbose is the base. Positional and Type-Magic notations override it, and JSON wins last.
      const config = {
        ...parseVerbose(element, prefix),
        ...parseColon(element, prefix, vocabulary),
        ...parseClass(element, prefix, vocabulary),
        ...parseMagic(element, prefix, vocabulary),
        ...parseJson(element, prefix),
      };
      for (const [key, value] of Object.entries(config)) {
        const allowed = vocabulary.values?.[`${prefix}-${key}`];
        for (const invalid of [key].filter(() => allowed !== undefined && !allowed.includes(value))) {
          delete config[invalid];
        }
      }
      const byEmptyConfig = {
        true: () => null,
        false: () => ({ module: vocabulary.prefixes[prefix], config }),
      };
      return byEmptyConfig[Object.keys(config).length === 0]();
    },
  };
  return byPrefix[Boolean(prefix)]();
}
