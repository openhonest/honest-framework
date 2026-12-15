// apply() (honest-DOM spec §2.2): write a state object back to the DOM through a manifest. Like
// collect, the DOM read is injected as `query(selector) -> [elements]`, so apply is testable without a
// real DOM. Only entries that declare a write shortcut and whose key is present in the state are
// written. A multi-match array supplies one value per element in query order. A scalar is
// broadcast, and a single match receives the complete value. It never adds or removes elements. Used for page-refresh recovery, multi-tab sync, and optimistic rollback.
import { writeShortcut } from "./shortcuts.js";

export function apply(manifest, state, query) {
  for (const key of Object.keys(manifest)) {
    const entry = manifest[key];
    for (const target of [entry].filter((item) => item.write !== undefined && Object.hasOwn(state, key))) {
      const writer = writeShortcut(target.write) ?? target.write;
      const elements = query(target.selector);
      const value = state[key];
      const values = elements.length > 1 && Array.isArray(value)
        ? value.slice(0, elements.length)
        : elements.map(() => value);
      values.forEach((next, index) => writer(elements[index], next));
    }
  }
}
