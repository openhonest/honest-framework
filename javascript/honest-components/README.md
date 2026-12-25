# Explicit component enhancement

Import the public handlers from `src/index.js` and pass the host's event bus
to `scan`. Scan each component root separately and call the returned teardown
functions before removing or reusing the root.

```js
const stops = [
  ...scan(root, bus, "[hc-tabs]", TABS_EVENTS, tabsHandle),
  ...scan(root, bus, "[hc-modal]", MODAL_EVENTS, modalHandle),
  ...scan(root, bus, "[hc-dropdown]", DROPDOWN_EVENTS, dropdownHandle),
];
```

The package manifest lists the supported attributes without discovering installed
components, and these behaviors take no enumerated options.

## Tabs

Render a direct tablist with button children and one direct panel per tab.
Set the initial selection, tab stops, and visibility on the server. Click,
Left, Right, Home, and End select a tab. Native buttons translate Enter and
Space into clicks, and navigation skips disabled buttons.

```html
<section hc-tabs>
  <div role="tablist" aria-label="Details">
    <button type="button" role="tab" id="a" aria-controls="summary" aria-selected="true">Summary</button>
    <button type="button" role="tab" id="b" aria-controls="history" aria-selected="false" tabindex="-1">History</button>
  </div>
  <div role="tabpanel" id="summary" aria-labelledby="a">Current status</div>
  <div role="tabpanel" id="history" aria-labelledby="b" hidden>Prior changes</div>
</section>
```

## Modal and dropdown

These handlers require browsers with native dialog commands, popovers, and
toggle events. The browser handles opening, dismissal, and focus restoration,
and both handlers mirror visibility to `aria-hidden` on toggle. The menu also
supports Up, Down, Home, and End on enabled direct menu buttons. Keep each
trigger and its target within the same component.

```html
<button type="button" commandfor="details" command="show-modal">Details</button>
<dialog hc-modal id="details" aria-label="Details" closedby="any">
  <button type="button" commandfor="details" command="close">Close</button>
</dialog>

<button type="button" popovertarget="actions" aria-haspopup="menu">Actions</button>
<div hc-dropdown popover id="actions" role="menu" aria-label="Actions">
  <button type="button" role="menuitem" autofocus>Edit</button>
  <button type="button" role="menuitem">Save</button>
</div>
```
