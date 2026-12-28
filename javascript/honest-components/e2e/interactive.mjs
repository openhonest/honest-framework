import assert from "node:assert/strict";

export async function interactive(page) {
  await page.evaluate(async () => {
    const api = await import("/src/index.js");
    document.body.innerHTML = `
      <button id="outside-btn" type="button">Outside</button>

      <button id="sw" type="button" role="switch" hc-switch aria-checked="false">Switch</button>
      <button id="acc" type="button" hc-accordion aria-expanded="false">Section</button>
      <button id="tog" type="button" hc-inline-toggle aria-pressed="false" data-state="off">Pin</button>

      <section id="tabs" hc-tabs>
        <div role="tablist">
          <button id="tab-first" type="button" role="tab" aria-selected="true" aria-controls="panel-one">First</button>
          <button type="button" disabled role="tab">Unavailable</button>
          <button id="tab-last" type="button" role="tab" aria-selected="false" aria-controls="panel-two" tabindex="-1"><span>Last</span></button>
        </div>
        <div role="tabpanel" id="panel-two" hidden>Second panel</div>
        <div role="tabpanel" id="panel-one">First panel</div>
      </section>

      <div id="drawer" hc-drawer data-open="false">
        <button id="drawer-open" type="button" data-drawer-open aria-expanded="false">Open drawer</button>
        <dialog id="drawer-dialog" data-drawer-panel aria-hidden="true" data-open="false" aria-label="Details">
          <div id="drawer-content">
            <button id="drawer-close" type="button" data-drawer-close>Close</button>
            <p id="drawer-body">Drawer details</p>
          </div>
        </dialog>
      </div>

      <div id="modal" hc-modal data-open="false">
        <button id="modal-open" type="button" data-modal-open aria-expanded="false">Open modal</button>
        <dialog id="modal-dialog" data-modal-panel aria-hidden="true" data-open="false" aria-label="Confirm">
          <div id="modal-content">
            <button id="modal-close" type="button" data-modal-close>Close modal</button>
          </div>
        </dialog>
      </div>

      <div id="dropdown" hc-dropdown data-open="false">
        <button id="dd-trigger" type="button" data-dropdown-trigger aria-haspopup="menu" aria-expanded="false">Actions</button>
        <div id="dd-menu" role="menu" hidden aria-hidden="true" data-open="false">
          <button id="dd-edit" type="button" role="menuitem" data-value="edit">Edit</button>
          <button id="dd-disabled" type="button" role="menuitem" disabled>Unavailable</button>
          <button id="dd-delete" type="button" role="menuitem">Delete</button>
        </div>
      </div>

      <div id="popover" hc-popover data-open="false">
        <button id="pop-trigger" type="button" data-popover-trigger aria-expanded="false">Info</button>
        <div id="pop-panel" data-popover-panel tabindex="-1" hidden aria-hidden="true" data-open="false">
          <p id="pop-body">Popover copy</p>
          <button id="pop-close" type="button" data-popover-close>Done</button>
        </div>
      </div>

      <div id="picker-single" hc-picker role="listbox" data-selected-count="0">
        <button id="ps-a" type="button" role="option" aria-selected="false" tabindex="0">Alpha</button>
        <button id="ps-dis" type="button" role="option" disabled aria-selected="false" tabindex="-1">Skip</button>
        <button id="ps-b" type="button" role="option" aria-selected="false" tabindex="-1">Beta</button>
      </div>

      <div id="picker-multi" hc-picker role="listbox" aria-multiselectable="true" data-selected-count="0">
        <button id="pm-a" type="button" role="option" aria-selected="false" tabindex="0">One</button>
        <button id="pm-dis" type="button" role="option" aria-disabled="true" aria-selected="false" tabindex="-1">Locked</button>
        <button id="pm-b" type="button" role="option" aria-selected="false" tabindex="-1">Two</button>
      </div>

      <section id="sel-bar" hc-selection-bar data-selected-count="0">
        <div id="sel-toolbar" role="toolbar" data-selection-toolbar hidden aria-hidden="true" data-open="false">
          <span id="sel-count" data-selection-count>0</span>
          <button id="sel-clear" type="button" data-selection-clear>Clear</button>
        </div>
        <input id="sel-all" type="checkbox" data-select-all aria-checked="false">
        <input id="sel-r1" type="checkbox" data-select-row>
        <input id="sel-r2" type="checkbox" data-select-row>
      </section>

      <section id="notices" hc-notice-band data-remaining-count="2">
        <span id="notice-count" data-notice-count>2</span>
        <div id="notice-1" data-notice>
          <p>First notice</p>
          <button id="dismiss-1" type="button" data-notice-dismiss>Dismiss 1</button>
        </div>
        <div id="notice-2" data-notice>
          <p>Second notice</p>
          <button id="dismiss-2" type="button" data-notice-dismiss>Dismiss 2</button>
        </div>
        <p id="notice-empty" data-notice-empty hidden>No notices left</p>
      </section>

      <span id="tooltip" hc-tooltip data-open="false">
        <button id="tip-btn" type="button" aria-describedby="tip-panel">Help</button>
        <span id="tip-panel" role="tooltip" aria-hidden="true" data-open="false">Shortcut guide</span>
      </span>`;

    const bus = {
      onEvent(el, type, handler) {
        el.addEventListener(type, handler);
        return () => el.removeEventListener(type, handler);
      },
    };
    const bindings = [
      ["[hc-switch]", api.SWITCH_EVENTS, api.handle],
      ["[hc-accordion]", api.ACCORDION_EVENTS, api.accordionHandle],
      ["[hc-inline-toggle]", api.INLINE_TOGGLE_EVENTS, api.inlineToggleHandle],
      ["[hc-tabs]", api.TABS_EVENTS, api.tabsHandle],
      ["[hc-drawer]", api.DRAWER_EVENTS, api.drawerHandle],
      ["[hc-modal]", api.MODAL_EVENTS, api.modalHandle],
      ["[hc-dropdown]", api.DROPDOWN_EVENTS, api.dropdownHandle],
      ["[hc-popover]", api.POPOVER_EVENTS, api.popoverHandle],
      ["[hc-picker]", api.PICKER_EVENTS, api.pickerHandle],
      ["[hc-selection-bar]", api.SELECTION_BAR_EVENTS, api.selectionBarHandle],
      ["[hc-notice-band]", api.NOTICE_BAND_EVENTS, api.noticeBandHandle],
      ["[hc-tooltip]", api.TOOLTIP_EVENTS, api.tooltipHandle],
    ];
    const enhanceAll = () => bindings.flatMap(([sel, events, fn]) => api.scan(document, bus, sel, events, fn));
    const stops = enhanceAll();
    if (stops.length !== 13 || enhanceAll().length !== 0) {
      throw new Error(`Unexpected subscription count: ${stops.length}`);
    }
    window.teardown = () => stops.forEach((stop) => stop());
  });

  const focus = async (id) => assert.equal(await page.evaluate(() => document.activeElement.id), id);

  // 1. switch, accordion, inline-toggle
  await page.click("#sw");
  assert.equal(await page.getAttribute("#sw", "aria-checked"), "true");
  await page.click("#acc");
  assert.equal(await page.getAttribute("#acc", "aria-expanded"), "true");
  await page.click("#tog");
  assert.equal(await page.getAttribute("#tog", "aria-pressed"), "true");
  assert.equal(await page.getAttribute("#tog", "data-state"), "on");
  await page.keyboard.press("Enter");
  assert.equal(await page.getAttribute("#tog", "aria-pressed"), "false");
  assert.equal(await page.getAttribute("#tog", "data-state"), "off");
  await page.keyboard.press("Space");
  assert.equal(await page.getAttribute("#tog", "aria-pressed"), "true");
  assert.equal(await page.getAttribute("#tog", "data-state"), "on");

  // 2. tabs
  await page.click("#tab-last span");
  await focus("tab-last");
  assert.equal(await page.isVisible("#panel-two"), true);
  assert.equal(await page.isVisible("#panel-one"), false);
  await page.keyboard.press("ArrowRight");
  await focus("tab-first");
  assert.equal(await page.getAttribute("#tab-first", "aria-selected"), "true");
  assert.equal(await page.isVisible("#panel-one"), true);
  await page.keyboard.press("End");
  await focus("tab-last");
  assert.equal(await page.getAttribute("#tab-last", "aria-selected"), "true");

  // 3. drawer (<dialog> open, Escape calls .close() and restores focus, close button, backdrop click)
  await page.click("#drawer-open");
  assert.equal(await page.evaluate(() => document.getElementById("drawer-dialog").open), true);
  assert.equal(await page.getAttribute("#drawer-dialog", "aria-hidden"), "false");
  assert.equal(await page.getAttribute("#drawer-dialog", "data-open"), "true");
  assert.equal(await page.getAttribute("#drawer-open", "aria-expanded"), "true");
  await focus("drawer-close");
  await page.click("#drawer-body");
  assert.equal(await page.evaluate(() => document.getElementById("drawer-dialog").open), true);
  await page.keyboard.press("Escape");
  assert.equal(await page.evaluate(() => document.getElementById("drawer-dialog").open), false);
  assert.equal(await page.getAttribute("#drawer-dialog", "aria-hidden"), "true");
  assert.equal(await page.getAttribute("#drawer-dialog", "data-open"), "false");
  assert.equal(await page.getAttribute("#drawer-open", "aria-expanded"), "false");
  await focus("drawer-open");
  await page.click("#drawer-open");
  await page.click("#drawer-close");
  assert.equal(await page.evaluate(() => document.getElementById("drawer-dialog").open), false);
  await focus("drawer-open");
  await page.click("#drawer-open");
  await page.evaluate(() => document.getElementById("drawer-dialog").dispatchEvent(new MouseEvent("click", { bubbles: true })));
  assert.equal(await page.evaluate(() => document.getElementById("drawer-dialog").open), false);
  await focus("drawer-open");

  // 4. modal (<dialog> open, Escape closes and restores focus, close button)
  await page.click("#modal-open");
  assert.equal(await page.evaluate(() => document.getElementById("modal-dialog").open), true);
  await focus("modal-close");
  await page.keyboard.press("Escape");
  assert.equal(await page.evaluate(() => document.getElementById("modal-dialog").open), false);
  assert.equal(await page.getAttribute("#modal-dialog", "aria-hidden"), "true");
  await focus("modal-open");
  await page.click("#modal-open");
  await page.click("#modal-close");
  assert.equal(await page.evaluate(() => document.getElementById("modal-dialog").open), false);
  await focus("modal-open");

  // 5. dropdown (trigger open/close, arrow nav skipping disabled, Escape focus return, Enter/Space selection)
  await page.click("#dd-trigger");
  assert.equal(await page.getAttribute("#dd-trigger", "aria-expanded"), "true");
  assert.equal(await page.isVisible("#dd-menu"), true);
  await focus("dd-edit");
  await page.keyboard.press("ArrowDown");
  await focus("dd-delete");
  await page.keyboard.press("Home");
  await focus("dd-edit");
  await page.keyboard.press("End");
  await focus("dd-delete");
  await page.keyboard.press("Escape");
  assert.equal(await page.getAttribute("#dd-trigger", "aria-expanded"), "false");
  assert.equal(await page.isVisible("#dd-menu"), false);
  await focus("dd-trigger");
  await page.keyboard.press("ArrowDown");
  await focus("dd-edit");
  await page.keyboard.press("Enter");
  assert.equal(await page.getAttribute("#dropdown", "data-selected"), "edit");
  assert.equal(await page.isVisible("#dd-menu"), false);
  await focus("dd-trigger");
  await page.click("#dd-trigger");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Space");
  assert.equal(await page.getAttribute("#dropdown", "data-selected"), "Delete");
  await focus("dd-trigger");

  // 6. popover (trigger toggle, inside stays open, outside closes, Escape returns focus)
  await page.click("#pop-trigger");
  assert.equal(await page.getAttribute("#pop-trigger", "aria-expanded"), "true");
  assert.equal(await page.isVisible("#pop-panel"), true);
  await page.click("#pop-body");
  assert.equal(await page.isVisible("#pop-panel"), true);
  await page.click("#outside-btn");
  assert.equal(await page.isVisible("#pop-panel"), false);
  assert.equal(await page.getAttribute("#pop-trigger", "aria-expanded"), "false");
  await page.click("#pop-trigger");
  await page.keyboard.press("Escape");
  assert.equal(await page.isVisible("#pop-panel"), false);
  await focus("pop-trigger");

  // 7. picker (single-select & multi-select, arrows skip disabled, Enter/Space selection, count)
  await page.click("#ps-a");
  assert.equal(await page.getAttribute("#picker-single", "data-selected-count"), "1");
  assert.equal(await page.getAttribute("#ps-a", "aria-selected"), "true");
  await page.keyboard.press("ArrowDown");
  await focus("ps-b");
  await page.keyboard.press("Enter");
  assert.equal(await page.getAttribute("#ps-b", "aria-selected"), "true");
  assert.equal(await page.getAttribute("#ps-a", "aria-selected"), "false");
  assert.equal(await page.getAttribute("#picker-single", "data-selected-count"), "1");

  await page.click("#pm-a");
  assert.equal(await page.getAttribute("#picker-multi", "data-selected-count"), "1");
  await page.keyboard.press("ArrowDown");
  await focus("pm-b");
  await page.keyboard.press("Space");
  assert.equal(await page.getAttribute("#picker-multi", "data-selected-count"), "2");
  assert.equal(await page.getAttribute("#pm-a", "aria-selected"), "true");
  assert.equal(await page.getAttribute("#pm-b", "aria-selected"), "true");
  await page.keyboard.press("Space");
  assert.equal(await page.getAttribute("#picker-multi", "data-selected-count"), "1");

  // 8. selection-bar (row toggle, indeterminate sync, select-all, clear, auto-hide)
  assert.equal(await page.isVisible("#sel-toolbar"), false);
  await page.click("#sel-r1");
  assert.equal(await page.getAttribute("#sel-bar", "data-selected-count"), "1");
  assert.equal(await page.textContent("#sel-count"), "1");
  assert.equal(await page.isVisible("#sel-toolbar"), true);
  assert.deepEqual(
    await page.evaluate(() => {
      const box = document.getElementById("sel-all");
      return { checked: box.checked, indeterminate: box.indeterminate, aria: box.getAttribute("aria-checked") };
    }),
    { checked: false, indeterminate: true, aria: "mixed" },
  );
  await page.click("#sel-r2");
  assert.equal(await page.getAttribute("#sel-bar", "data-selected-count"), "2");
  assert.deepEqual(
    await page.evaluate(() => {
      const box = document.getElementById("sel-all");
      return { checked: box.checked, indeterminate: box.indeterminate, aria: box.getAttribute("aria-checked") };
    }),
    { checked: true, indeterminate: false, aria: "true" },
  );
  await page.click("#sel-clear");
  assert.equal(await page.getAttribute("#sel-bar", "data-selected-count"), "0");
  assert.equal(await page.isVisible("#sel-toolbar"), false);
  await page.click("#sel-all");
  assert.equal(await page.getAttribute("#sel-bar", "data-selected-count"), "2");
  assert.equal(await page.isVisible("#sel-toolbar"), true);
  await page.click("#sel-all");
  assert.equal(await page.getAttribute("#sel-bar", "data-selected-count"), "0");
  assert.equal(await page.isVisible("#sel-toolbar"), false);

  // 9. notice-band (dismiss hides notice, sets data-dismissed, updates count, reveals empty state)
  assert.equal(await page.isVisible("#notice-empty"), false);
  await page.click("#dismiss-1");
  assert.equal(await page.isVisible("#notice-1"), false);
  assert.equal(await page.getAttribute("#notice-1", "data-dismissed"), "true");
  assert.equal(await page.getAttribute("#notices", "data-remaining-count"), "1");
  assert.equal(await page.textContent("#notice-count"), "1");
  assert.equal(await page.isVisible("#notice-empty"), false);
  await focus("dismiss-2");
  await page.click("#dismiss-2");
  assert.equal(await page.isVisible("#notice-2"), false);
  assert.equal(await page.getAttribute("#notices", "data-remaining-count"), "0");
  assert.equal(await page.getAttribute("#notices", "data-empty"), "true");
  assert.equal(await page.isVisible("#notice-empty"), true);

  // 10. tooltip (hover, leave, focus, Escape)
  await page.hover("#tip-btn");
  assert.equal(await page.getAttribute("#tip-panel", "aria-hidden"), "false");
  assert.equal(await page.getAttribute("#tip-panel", "data-open"), "true");
  await page.hover("#outside-btn");
  assert.equal(await page.getAttribute("#tip-panel", "aria-hidden"), "true");
  assert.equal(await page.getAttribute("#tip-panel", "data-open"), "false");
  await page.focus("#tip-btn");
  assert.equal(await page.getAttribute("#tip-panel", "aria-hidden"), "false");
  assert.equal(await page.getAttribute("#tip-panel", "data-open"), "true");
  await page.keyboard.press("Escape");
  assert.equal(await page.getAttribute("#tip-panel", "aria-hidden"), "true");
  assert.equal(await page.getAttribute("#tip-panel", "data-open"), "false");

  // Teardown removes all hc-enhanced markers and listeners
  await page.evaluate(() => window.teardown());
  assert.equal(await page.locator("[hc-enhanced]").count(), 0);
  await page.click("#sw");
  assert.equal(await page.getAttribute("#sw", "aria-checked"), "true");
  console.log("e2e: passed — all 12 interactive primitives and teardown verified in Chromium.");
}
