// The modal behaviour (honest-components §2.4): open trigger, close button, backdrop click,
// Escape dismissal with focus return, and native dialog toggle synchronization.
import { eventControl, ownedControls } from "./navigation.js";

export const MODAL_EVENTS = ["click", "keydown", "toggle"];

function modalOpenPatch(panel, openers, closers) {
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

function modalClosePatch(panel, openers, preventDefault) {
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

function modalInteract(root, event) {
  const panel = ownedControls(root, "[data-modal-panel]")[0];
  const openers = ownedControls(root, "[data-modal-open]");
  const closers = ownedControls(root, "[data-modal-close]");
  const backdrops = ownedControls(root, "[data-modal-backdrop]");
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
      ? modalOpenPatch(panel, openers, closers)
      : open && (clickClose || escapeClose)
        ? modalClosePatch(panel, openers, escapeClose)
        : null;
}

export function modalHandle(root, event) {
  return event.type === "toggle"
    ? { "aria-hidden": String(!root.open) }
    : modalInteract(root, event);
}
