import { eventControl, ownedControls, navigationTarget } from "./navigation.js";

export const TABS_EVENTS = ["click", "keydown"];

// Server-rendered button tabs name their panels by ID, independent of panel order.
export function tabsHandle(root, event) {
  const tabs = ownedControls(root, ':scope > [role="tablist"] > [role="tab"]:enabled');
  const keyboard = event.type === "keydown";
  const selected = keyboard
    ? navigationTarget(tabs, event, "ArrowLeft", "ArrowRight")
    : eventControl(tabs, event.target);
  return selected ? selectTab(root, tabs, selected, keyboard) : null;
}

function selectTab(root, tabs, selected, keyboard) {
  const active = selected.getAttribute("aria-controls");
  const panels = ownedControls(root, ':scope > [role="tabpanel"]');
  return {
    _preventDefault: keyboard,
    _focus: selected,
    _updates: [
      ...tabs.map((tab) => [tab, {
        "aria-selected": String(tab === selected),
        tabindex: tab === selected ? "0" : "-1",
      }]),
      ...panels.map((panel) => [panel, { hidden: panel.getAttribute("id") === active ? null : "" }]),
    ],
  };
}
