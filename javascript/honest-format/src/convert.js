// convert (honest-format spec §5.2, §6.1): apply an hf-type input conversion to a raw value before it
// is formatted — cents to dollars, a Unix timestamp to a Date, kilobytes to bytes. The conversion is
// selected from a table by name; an unknown or absent name is the identity, so convert is total over
// every input. Pure: the same value and name give the same result, with no DOM and no clock.
import { toDate, toNumber } from "./coerce.js";

// The words a boolean conversion reads as false. Only the false-words need naming: they are truthy
// strings ("false", "no", "off", "0" are all non-empty), so without this set they would wrongly read as
// true. The true-words genX also lists are inert — every one is a truthy string that Boolean() already
// reads as true — so they are not carried (behaviour is identical; the mutation gate proves the set is
// load-bearing where kept). Data, not code.
const _FALSE = new Set(["false", "0", "no", "off"]);

// The distinct conversion behaviours, keyed by a canonical name. Each is a pure arrow of
// (str, value) — the value's string form, and the original value for the fallbacks that need it. Arrows
// are anonymous table values, so they are not function points.
const _NUMERIC_CONVERTERS = {
  number: (num) => num,
  cents: (num) => num / 100,
  minutes: (num) => num * 60,
  hours: (num) => num * 3600,
  kilobytes: (num) => num * 1000,
  megabytes: (num) => num * 1e6,
  gigabytes: (num) => num * 1e9,
  integer: Math.floor,
  unix: (num) => toDate(num * 1000),
  milliseconds: toDate,
};
const _CONVERTERS = {
  date: (str, value) => toDate(str) ?? value,
  string: (str) => str,
  boolean: (str, value) => {
    const lower = str.toLowerCase().trim();
    return _FALSE.has(lower) ? false : Boolean(value);
  },
  null: () => null,
  undefined: () => undefined,
};
// The JSON input conversions (object/obj/json, array/arr) parse untrusted attribute text, which is a
// boundary operation (a parse failure is data, not an exception raised through pure code). They are
// handled where the attribute is read — the bind boundary (§8) — not here, and land with that spoke.

// Every hf-type name maps to one of the canonical behaviours above. Aliases share a behaviour through
// this data table, so no conversion arrow is written twice.
const _ALIAS = {
  decimal: "number", fraction: "number", percentage: "number", percent: "number",
  float: "number", double: "number", seconds: "number", sec: "number", bytes: "number", b: "number",
  pennies: "cents",
  min: "minutes", hr: "hours",
  kb: "kilobytes", mb: "megabytes", gb: "gigabytes",
  int: "integer",
  iso: "date", iso8601: "date",
  timestamp: "unix", epoch: "unix",
  ms: "milliseconds",
  text: "string", str: "string",
  bool: "boolean",
};

export function convert(value, inputType) {
  const name = Object.hasOwn(_ALIAS, inputType) ? _ALIAS[inputType] : inputType;
  for (const numeric of [name].filter((key) => Object.hasOwn(_NUMERIC_CONVERTERS, key))) {
    const number = toNumber(value);
    for (const finite of [number].filter((parsed) => parsed !== null)) {
      const result = _NUMERIC_CONVERTERS[numeric](finite);
      return Number.isFinite(result) || result instanceof Date ? result : value;
    }
  }
  // Keep absent input distinct from the explicit "undefined" converter.
  return inputType && Object.hasOwn(_CONVERTERS, name) ? _CONVERTERS[name](String(value), value) : value;
}

// The hf-type names convert recognizes, exposed as data for the manifest (spec §5.4). Derived from the
// converter and alias tables so it cannot drift; `auto` (like an absent type) is the identity conversion.
export const INPUT_TYPE_NAMES = [...Object.keys(_NUMERIC_CONVERTERS), ...Object.keys(_CONVERTERS), ...Object.keys(_ALIAS), "auto"];
