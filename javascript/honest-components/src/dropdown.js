// The dropdown behaviour (honest-components §2.4): trigger open/close with aria-expanded,
// ArrowUp/ArrowDown/Home/End menu navigation, Enter/Space/click selection, Escape focus return,
// and outside-focus dismissal.
import { ACTIVATION_KEYS } from "./enhance.js";
import { eventControl, navigationTarget, ownedControls } from "./navigation.js";

export const DROPDOWN_EVENTS = ["click", "keydown", "focusout"];

function dropdownStatePatch(menu, triggers, open, focusTarget, preventDefault) {
  return {
    "data-open": String(open),
    _preventDefault: preventDefault,
    _focus: focusTarget,
    _updates: [
      [menu, { hidden: open ? null : "", "aria-hidden": String(!open), "data-open": String(open) }],
      ...triggers.map((trigger) => [trigger, { "aria-expanded": String(open) }]),
    ],
  };
}

function dropdownSelectPatch(menu, triggers, items, selected, preventDefault) {
  return {
    "data-open": "false",
    "data-selected": selected.getAttribute("data-value") ?? selected.textContent.trim(),
    _preventDefault: preventDefault,
    _focus: triggers[0] ?? null,
    _updates: [
      [menu, { hidden: "", "aria-hidden": "true", "data-open": "false" }],
      ...triggers.map((trigger) => [trigger, { "aria-expanded": "false" }]),
      ...items.map((item) => [item, { "data-selected": String(item === selected) }]),
    ],
  };
}

function dropdownKey(menu, triggers, items, open, event) {
  const onTrigger = Boolean(eventControl(triggers, event.target));
  const openArrow = !open && onTrigger && (event.key === "ArrowDown" || event.key === "ArrowUp");
  const entry = event.key === "ArrowUp" ? items.at(-1) : items[0];
  const moved = open ? navigationTarget(items, event, "ArrowUp", "ArrowDown") : null;
  const activeItem = open && ACTIVATION_KEYS.has(event.key) ? eventControl(items, event.target) : null;
  const escapeKey = open && event.key === "Escape";
  return openArrow
    ? dropdownStatePatch(menu, triggers, true, entry ?? menu, true)
    : escapeKey
      ? dropdownStatePatch(menu, triggers, false, triggers[0] ?? null, true)
      : moved
        ? { _focus: moved, _preventDefault: true }
        : activeItem
          ? dropdownSelectPatch(menu, triggers, items, activeItem, true)
          : null;
}

export function dropdownHandle(root, event) {
  const menu = ownedControls(root, '[role="menu"]')[0];
  const triggers = ownedControls(root, "[data-dropdown-trigger]");
  const items = menu ? ownedControls(menu, ':scope > [role="menuitem"]:enabled') : [];
  const open = menu?.getAttribute("data-open") === "true";
  const triggerClick = event.type === "click" && Boolean(eventControl(triggers, event.target));
  const itemClick = event.type === "click" && open ? eventControl(items, event.target) : null;
  const focusLeft = event.type === "focusout" && open && (!event.relatedTarget || !root.contains(event.relatedTarget));
  return !menu
    ? null
    : triggerClick
      ? dropdownStatePatch(menu, triggers, !open, !open ? (items[0] ?? menu) : triggers[0], false)
      : itemClick
        ? dropdownSelectPatch(menu, triggers, items, itemClick, false)
        : event.type === "keydown"
          ? dropdownKey(menu, triggers, items, open, event)
          : focusLeft
            ? dropdownStatePatch(menu, triggers, false, null, false)
            : null;
}
