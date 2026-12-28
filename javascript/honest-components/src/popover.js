// The popover behaviour (honest-components §2.4): trigger toggle, close button, Escape dismissal
// with focus return, outside-click/focusout dismissal, and native popover toggle synchronization.
import { eventControl, ownedControls } from "./navigation.js";

export const POPOVER_EVENTS = ["click", "keydown", "focusout", "toggle"];

function popoverPatch(panel, triggers, open, focusTarget, preventDefault) {
  return {
    "data-open": String(open),
    _preventDefault: preventDefault,
    _focus: focusTarget,
    _updates: [
      [panel, { hidden: open ? null : "", "aria-hidden": String(!open), "data-open": String(open) }],
      ...triggers.map((trigger) => [trigger, { "aria-expanded": String(open) }]),
    ],
  };
}

export function popoverHandle(root, event) {
  const panel = ownedControls(root, "[data-popover-panel]")[0];
  const triggers = ownedControls(root, "[data-popover-trigger]");
  const closers = ownedControls(root, "[data-popover-close]");
  const open = panel?.getAttribute("data-open") === "true";
  const triggerClick = event.type === "click" && Boolean(eventControl(triggers, event.target));
  const closeClick = event.type === "click" && Boolean(eventControl(closers, event.target));
  const outsideClick = event.type === "click" && !root.contains(event.target);
  const escapeKey = event.type === "keydown" && event.key === "Escape";
  const focusLeft = event.type === "focusout" && (!event.relatedTarget || !root.contains(event.relatedTarget));
  const toggleState = event.type === "toggle" && Boolean(panel?.matches?.(":popover-open"));
  return !panel
    ? null
    : event.type === "toggle"
      ? popoverPatch(panel, triggers, toggleState, null, false)
      : triggerClick
        ? popoverPatch(panel, triggers, !open, !open ? (closers[0] ?? panel) : triggers[0], false)
        : open && (closeClick || escapeKey)
          ? popoverPatch(panel, triggers, false, triggers[0] ?? null, escapeKey)
          : open && (outsideClick || focusLeft)
            ? popoverPatch(panel, triggers, false, null, false)
            : null;
}
