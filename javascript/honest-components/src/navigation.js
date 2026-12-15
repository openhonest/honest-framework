// Only direct controls of this widget, excluding nested component roots.
export function ownedControls(root, selector) {
  const owner = root.closest("[data-component]");
  return Array.from(root.querySelectorAll(selector)).filter(
    (item) => item.closest("[data-component]") === owner,
  );
}

// A label or icon may be clicked inside the button. Events from a component
// mounted inside that button belong to the nested component instead.
export function eventControl(items, target) {
  const owner = target.closest("[data-component]");
  return items.find((item) => item.contains(target) && item.closest("[data-component]") === owner);
}

// The caller supplies the axis. Native buttons own their click activation.
export function navigationTarget(items, event, previous, next) {
  const current = eventControl(items, event.target);
  const index = items.indexOf(current);
  const keys = new Map([
    [previous, items.at(index - 1)],
    [next, items[index + 1] ?? items[0]],
    ["Home", items[0]],
    ["End", items.at(-1)],
  ]);
  return current && keys.get(event.key);
}
