// The inline-toggle behaviour (honest-components §2.4): a toggle button that keeps
// aria-pressed and data-state ("on" | "off") synchronized on click, Enter, and Space.
import { ACTIVATION_KEYS } from "./enhance.js";

export const INLINE_TOGGLE_EVENTS = ["click", "keydown"];

export function inlineTogglePressed(el) {
  return el.getAttribute("aria-pressed") !== "true";
}

export function inlineToggleHandle(el, event) {
  const pressed = inlineTogglePressed(el);
  const byActivation = {
    true: () => null,
    false: () => ({
      "aria-pressed": String(pressed),
      "data-state": pressed ? "on" : "off",
      _preventDefault: event.type === "keydown",
    }),
  };
  return byActivation[event.type === "keydown" && !ACTIVATION_KEYS.has(event.key)]();
}
