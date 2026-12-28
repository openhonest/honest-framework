// The drawer behaviour (honest-components §2.4): open trigger, close button, backdrop click,
// and Escape dismissal driving native dialog showModal/close, open/aria-hidden/data-open, and focus return.
import { eventControl, ownedControls } from "./navigation.js";

export const DRAWER_EVENTS = ["click", "keydown"];

function drawerOpenPatch(panel, openers, closers) {
  return {
    "data-open": "true",
    _calls: [[panel, "showModal"]],
    _focus: closers[0] ?? panel,
    _updates: [
      [panel, { open: "", "aria-hidden": "false", "data-open": "true" }],
      ...openers.map((trigger) => [trigger, { "aria-expanded": "true" }]),
    ],
  };
}

function drawerClosePatch(panel, openers, preventDefault) {
  return {
    "data-open": "false",
    _preventDefault: preventDefault,
    _calls: [[panel, "close"]],
    _focus: openers[0] ?? null,
    _updates: [
      [panel, { open: null, "aria-hidden": "true", "data-open": "false" }],
      ...openers.map((trigger) => [trigger, { "aria-expanded": "false" }]),
    ],
  };
}

export function drawerHandle(root, event) {
  const panel = ownedControls(root, "[data-drawer-panel]")[0];
  const openers = ownedControls(root, "[data-drawer-open]");
  const closers = ownedControls(root, "[data-drawer-close]");
  const backdrops = ownedControls(root, "[data-drawer-backdrop]");
  const open = Boolean(panel?.open) || panel?.getAttribute("data-open") === "true";
  const wantOpen = event.type === "click" && Boolean(eventControl(openers, event.target)) && !open;
  const clickClose = event.type === "click" && (
    Boolean(eventControl(closers, event.target))
    || event.target === panel
    || Boolean(eventControl(backdrops, event.target))
  );
  const escapeClose = event.type === "keydown" && event.key === "Escape";
  return !panel
    ? null
    : wantOpen
      ? drawerOpenPatch(panel, openers, closers)
      : open && (clickClose || escapeClose)
        ? drawerClosePatch(panel, openers, escapeClose)
        : null;
}
