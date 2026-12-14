import { ownedControls, navigationTarget } from "./navigation.js";

// The native popover and its popovertarget button own activation, expanded
// state, outside clicks and Escape. Arrow keys move among enabled buttons.
export const DROPDOWN_EVENTS = ["toggle", "keydown"];

export function dropdownHandle(menu, event) {
  return event.type === "toggle"
    ? { "aria-hidden": String(!menu.matches(":popover-open")) }
    : menuNavigation(menu, event);
}

function menuNavigation(menu, event) {
  const items = ownedControls(menu, ':scope > [role="menuitem"]:enabled');
  const target = navigationTarget(items, event, "ArrowUp", "ArrowDown");
  return target ? { _focus: target, _preventDefault: true } : null;
}
