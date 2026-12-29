// The selection-bar behaviour (honest-components §2.4): synchronizes row checkboxes,
// select-all checked/indeterminate state, clear action, live count, and toolbar visibility.
import { eventControl, ownedControls } from "./navigation.js";

export const SELECTION_BAR_EVENTS = ["change", "click"];

function selectionPatch(rows, selectAlls, toolbars, counters, count, rowProps) {
  const total = rows.length;
  const all = total > 0 && count === total;
  const mixed = count > 0 && count < total;
  const empty = count === 0;
  return {
    "data-selected-count": String(count),
    _updates: [
      ...selectAlls.map((box) => [box, { "aria-checked": mixed ? "mixed" : String(all) }]),
      ...toolbars.map((bar) => [bar, { hidden: empty ? "" : null, "aria-hidden": String(empty), "data-open": String(!empty) }]),
    ],
    _props: [
      ...rowProps,
      ...selectAlls.map((box) => [box, { checked: all, indeterminate: mixed }]),
      ...counters.map((counter) => [counter, { textContent: String(count) }]),
    ],
  };
}

export function selectionBarHandle(root, event) {
  const rows = ownedControls(root, "[data-select-row]:enabled");
  const selectAlls = ownedControls(root, "[data-select-all]");
  const clears = ownedControls(root, "[data-selection-clear]");
  const toolbars = ownedControls(root, "[data-selection-toolbar]");
  const counters = ownedControls(root, "[data-selection-count]");
  const clearClick = event.type === "click" && Boolean(eventControl(clears, event.target));
  const toggleAll = event.type === "change" && selectAlls.includes(event.target);
  const toggleRow = event.type === "change" && rows.includes(event.target);
  const allChecked = Boolean(event.target.checked);
  return clearClick
    ? selectionPatch(rows, selectAlls, toolbars, counters, 0, rows.map((row) => [row, { checked: false }]))
    : toggleAll
      ? selectionPatch(rows, selectAlls, toolbars, counters, allChecked ? rows.length : 0, rows.map((row) => [row, { checked: allChecked }]))
      : toggleRow
        ? selectionPatch(rows, selectAlls, toolbars, counters, rows.filter((row) => row.checked).length, [])
        : null;
}
