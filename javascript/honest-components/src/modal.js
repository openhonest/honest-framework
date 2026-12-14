// A native dialog owns modality, focus trapping, Escape and focus restoration.
// Read the live state even when rapid open/close events have been coalesced.
export const MODAL_EVENTS = ["toggle"];

export function modalHandle(dialog, event) {
  return { "aria-hidden": String(!dialog.open) };
}
