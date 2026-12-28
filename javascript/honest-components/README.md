# Explicit component enhancement

Import the public handlers from `src/index.js` and pass the host's event bus
to `scan`. Scan each component root separately and call the returned teardown
functions before removing or reusing the root.

```js
const stops = [
  ...scan(root, bus, "[hc-accordion]", ACCORDION_EVENTS, accordionHandle),
  ...scan(root, bus, "[hc-drawer]", DRAWER_EVENTS, drawerHandle),
  ...scan(root, bus, "[hc-dropdown]", DROPDOWN_EVENTS, dropdownHandle),
  ...scan(root, bus, "[hc-inline-toggle]", INLINE_TOGGLE_EVENTS, inlineToggleHandle),
  ...scan(root, bus, "[hc-modal]", MODAL_EVENTS, modalHandle),
  ...scan(root, bus, "[hc-notice-band]", NOTICE_BAND_EVENTS, noticeBandHandle),
  ...scan(root, bus, "[hc-picker]", PICKER_EVENTS, pickerHandle),
  ...scan(root, bus, "[hc-popover]", POPOVER_EVENTS, popoverHandle),
  ...scan(root, bus, "[hc-selection-bar]", SELECTION_BAR_EVENTS, selectionBarHandle),
  ...scan(root, bus, "[hc-switch]", SWITCH_EVENTS, handle),
  ...scan(root, bus, "[hc-tabs]", TABS_EVENTS, tabsHandle),
  ...scan(root, bus, "[hc-tooltip]", TOOLTIP_EVENTS, tooltipHandle),
];
```

The package `manifest.json` declares all 12 universal interactive behaviors.
It does not discover installed components.

## Primitives

- **`accordion`**: toggles `aria-expanded` on click, `Enter`, and `Space`.
- **`drawer`**: open trigger (`[data-drawer-open]`), close button (`[data-drawer-close]`), backdrop click (`<dialog>` or `[data-drawer-backdrop]`), and `Escape` key calling `.showModal()`/`.close()` on `[data-drawer-panel]`, syncing `open`, `aria-hidden`, `data-open`, `aria-expanded`, and returning focus to the trigger.
- **`dropdown`**: trigger (`[data-dropdown-trigger]`) opens/closes `[role="menu"]` with `aria-expanded`, `ArrowDown`/`ArrowUp`/`Home`/`End` navigation across enabled `[role="menuitem"]` controls, `Enter`/`Space`/click selection (`data-selected`), `Escape` focus return, and outside-focus dismissal.
- **`inline-toggle`**: toggles `aria-pressed` and `data-state` (`on`/`off`) on click, `Enter`, and `Space`.
- **`modal`**: open/close/backdrop/`Escape` focus-return semantics on `[data-modal-panel]` plus native `<dialog>` `toggle` synchronization.
- **`notice-band`**: dismiss button (`[data-notice-dismiss]`) hides its `[data-notice]` (`hidden`, `data-dismissed="true"`), updates `data-remaining-count` / `[data-notice-count]`, shifts focus to the next remaining notice, and reveals `[data-notice-empty]` when zero remain.
- **`picker`**: single-select and `aria-multiselectable="true"` multi-select listbox with `ArrowUp`/`ArrowDown`/`Home`/`End` roving `tabindex`, `Enter`/`Space`/click selection, `data-selected-count`, and disabled/`aria-disabled` skipping.
- **`popover`**: trigger (`[data-popover-trigger]`) toggles `[data-popover-panel]` with `aria-expanded`, `[data-popover-close]`, `Escape` focus return, outside-click/`focusout` dismissal, and native `toggle` sync.
- **`selection-bar`**: row checkboxes (`[data-select-row]`), `[data-select-all]` checked/`indeterminate`/`aria-checked="mixed"` sync, `[data-selection-clear]`, `data-selected-count` / `[data-selection-count]`, and `[data-selection-toolbar]` auto-hide at 0 selected.
- **`switch`**: toggles `aria-checked` on click, `Enter`, and `Space`.
- **`tabs`**: click and `ArrowLeft`/`ArrowRight`/`Home`/`End` roving `tabindex`, `aria-selected`, and `hidden` panel switching by `aria-controls`.
- **`tooltip`**: `mouseenter`/`mouseleave`, `focusin`/`focusout`, and `Escape` dismissal syncing `aria-hidden` and `data-open` on `[role="tooltip"]`.
