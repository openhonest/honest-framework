// The tooltip behaviour (honest-components §2.4): pointer hover, keyboard focus,
// and Escape dismissal controlling aria-hidden and data-open on the owned tooltip panel.
import { ownedControls } from "./navigation.js";

export const TOOLTIP_EVENTS = ["mouseenter", "mouseleave", "focusin", "focusout", "keydown"];

function tooltipPatch(panel, open, preventDefault) {
  return {
    "data-open": String(open),
    _preventDefault: preventDefault,
    _updates: [[panel, { "aria-hidden": String(!open), "data-open": String(open) }]],
  };
}

export function tooltipHandle(root, event) {
  const panel = ownedControls(root, '[role="tooltip"]')[0];
  const open = panel?.getAttribute("data-open") === "true";
  const leaving = !event.relatedTarget || !root.contains(event.relatedTarget);
  const actions = new Map([
    ["mouseenter", () => tooltipPatch(panel, true, false)],
    ["focusin", () => tooltipPatch(panel, true, false)],
    ["mouseleave", () => tooltipPatch(panel, false, false)],
    ["focusout", () => (leaving ? tooltipPatch(panel, false, false) : null)],
    ["keydown", () => (event.key === "Escape" && open ? tooltipPatch(panel, false, true) : null)],
  ]);
  return panel && actions.has(event.type) ? actions.get(event.type)() : null;
}
