// coerce (honest-format spec §6.2, §6.3): the pure value coercion the converters and formatters share
// — a value to a number, returning null when the value does not parse. Returning null (not NaN) lets a
// caller fall back to the value's string form rather than propagate an unusable result (§5.1, the
// total-fallback rule). Pure: no DOM, no clock.

// A value to a number, or null when it does not parse. parseFloat reads a leading numeric prefix and
// yields NaN for non-numeric text; only finite results can be formatted or scaled.
export function toNumber(value) {
  const parsed = parseFloat(String(value));
  return Number.isFinite(parsed) ? parsed : null;
}

// A value to a Date, or null when it does not parse. `new Date(value)` constructs deterministically from
// its argument (it is the argument-less `new Date()` that reads the clock); an unparseable value is a
// Date whose time is NaN, which collapses to null so the caller has one "not a date" signal.
export function toDate(value) {
  const date = new Date(typeof value === "number" || value instanceof Date ? value : String(value));
  return Number.isNaN(date.getTime()) ? null : date;
}
