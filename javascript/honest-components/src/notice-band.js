// The notice-band behaviour (honest-components §2.4): dismissing an owned notice hides it,
// marks data-dismissed="true", updates remaining count, reveals empty state, and moves focus.
import { eventControl, ownedControls } from "./navigation.js";

export const NOTICE_BAND_EVENTS = ["click"];

function noticeDismissPatch(notices, dismissed, empties, counters) {
  const active = notices.filter((item) => item !== dismissed && item.getAttribute("data-dismissed") !== "true");
  const remaining = active.length;
  const nextFocus = active[0] ? ownedControls(active[0], "[data-notice-dismiss]")[0] : null;
  return {
    "data-remaining-count": String(remaining),
    "data-empty": String(remaining === 0),
    _focus: nextFocus,
    _updates: [
      [dismissed, { hidden: "", "data-dismissed": "true" }],
      ...empties.map((empty) => [empty, { hidden: remaining === 0 ? null : "" }]),
    ],
    _props: counters.map((counter) => [counter, { textContent: String(remaining) }]),
  };
}

export function noticeBandHandle(root, event) {
  const buttons = ownedControls(root, "[data-notice-dismiss]");
  const button = eventControl(buttons, event.target);
  const notices = ownedControls(root, "[data-notice]");
  const dismissed = button ? notices.find((item) => item.contains(button)) : null;
  const empties = ownedControls(root, "[data-notice-empty]");
  const counters = ownedControls(root, "[data-notice-count]");
  return dismissed ? noticeDismissPatch(notices, dismissed, empties, counters) : null;
}
