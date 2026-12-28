// The picker behaviour (honest-components §2.4): single-select and aria-multiselectable
// listbox with vertical keyboard navigation, roving tabindex, disabled skipping, and count.
import { ACTIVATION_KEYS } from "./enhance.js";
import { eventControl, navigationTarget, ownedControls } from "./navigation.js";

export const PICKER_EVENTS = ["click", "keydown"];

function selectOption(options, selected, multi, preventDefault) {
  const states = options.map((option) => [
    option,
    option === selected
      ? (multi ? option.getAttribute("aria-selected") !== "true" : true)
      : (multi && option.getAttribute("aria-selected") === "true"),
  ]);
  const count = states.filter(([, isSelected]) => isSelected).length;
  return {
    "data-selected-count": String(count),
    _preventDefault: preventDefault,
    _focus: selected,
    _updates: states.map(([option, isSelected]) => [option, {
      "aria-selected": String(isSelected),
      tabindex: option === selected ? "0" : "-1",
    }]),
  };
}

function focusOption(options, target) {
  return {
    _preventDefault: true,
    _focus: target,
    _updates: options.map((option) => [option, { tabindex: option === target ? "0" : "-1" }]),
  };
}

export function pickerHandle(root, event) {
  const options = ownedControls(root, '[role="option"]:not(:disabled):not([aria-disabled="true"])');
  const multi = root.getAttribute("aria-multiselectable") === "true";
  const current = eventControl(options, event.target);
  const moved = event.type === "keydown" ? navigationTarget(options, event, "ArrowUp", "ArrowDown") : null;
  const activated = event.type === "click" || (event.type === "keydown" && ACTIVATION_KEYS.has(event.key));
  return moved
    ? focusOption(options, moved)
    : activated && current
      ? selectOption(options, current, multi, event.type === "keydown")
      : null;
}
