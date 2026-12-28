import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import * as api from "../src/index.js";

const toCamel = (name) => name.replace(/-([a-z])/g, (_, ch) => ch.toUpperCase());
const toUpperSnake = (name) => name.replace(/-/g, "_").toUpperCase();

test("the behavior vocabulary resolves to public handlers and subscriptions", () => {
  const manifest = JSON.parse(readFileSync(new URL("../manifest.json", import.meta.url)));
  assert.deepEqual(manifest.behaviors, [
    "accordion",
    "drawer",
    "dropdown",
    "inline-toggle",
    "modal",
    "notice-band",
    "picker",
    "popover",
    "selection-bar",
    "switch",
    "tabs",
    "tooltip",
  ]);
  for (const name of manifest.behaviors) {
    const handlerName = name === "switch" ? "handle" : `${toCamel(name)}Handle`;
    assert.equal(typeof api[handlerName], "function", `missing handler ${handlerName}`);
    assert.ok(api[`${toUpperSnake(name)}_EVENTS`].length, `missing events for ${name}`);
  }
});

function control(owner, attrs = {}, extra = {}) {
  const node = {
    attrs: { ...attrs },
    focused: false,
    children: [],
    calls: [],
    textContent: "",
    closest(selector) {
      assert.equal(selector, "[data-component]");
      return owner;
    },
    contains(target) {
      return target === this || target?.parent === this || this.children.some((c) => c.contains(target));
    },
    getAttribute(name) {
      return name in this.attrs ? this.attrs[name] : null;
    },
    setAttribute(name, value) {
      this.attrs[name] = value;
    },
    removeAttribute(name) {
      delete this.attrs[name];
    },
    focus() {
      this.focused = true;
    },
    ...extra,
  };
  return node;
}

test("tabs select by controls ID, wrap, and ignore other keys and foreign components", () => {
  assert.deepEqual(api.TABS_EVENTS, ["click", "keydown"]);
  const root = control("outer");
  const tabs = ["a", "b", "c"].map((id) => control("outer", { "aria-controls": id }));
  const panels = ["c", "a", "b"].map((id) => control("outer", { id, hidden: "" }));
  const foreign = control("inner", { id: "a" });
  root.querySelectorAll = (selector) =>
    ({
      ':scope > [role="tablist"] > [role="tab"]:enabled': [...tabs, foreign],
      ':scope > [role="tabpanel"]': [...panels, foreign],
    })[selector];
  const [a, b, c] = tabs;
  for (const [target, key, selected] of [
    [{ ...control("outer"), parent: b }, undefined, b],
    [a, "ArrowLeft", c],
    [c, "ArrowRight", a],
    [b, "Home", a],
    [a, "End", c],
    [b, "ArrowLeft", a],
    [a, "ArrowRight", b],
  ]) {
    const event = key ? { type: "keydown", target, key } : { type: "click", target };
    const before = JSON.stringify([tabs, panels]);
    const changes = api.tabsHandle(root, event);
    assert.equal(JSON.stringify([tabs, panels]), before);
    assert.equal(changes._preventDefault, !!key);
    api.applyChanges(root, changes);
    assert.deepEqual(root.attrs, {});
    for (const tab of tabs) {
      assert.equal(tab.focused, tab === selected);
      tab.focused = false;
      assert.equal(tab.attrs["aria-selected"], String(tab === selected));
      assert.equal(tab.attrs.tabindex, tab === selected ? "0" : "-1");
    }
    for (const panel of panels) {
      assert.equal(panel.attrs.hidden, panel.attrs.id === selected.attrs["aria-controls"] ? undefined : "");
    }
    assert.deepEqual(foreign.attrs, { id: "a" });
  }
  for (const target of [foreign, panels[0], { ...control("inner"), parent: a }]) {
    assert.equal(api.tabsHandle(root, { type: "click", target }), null);
  }
  assert.equal(api.tabsHandle(root, { type: "keydown", key: "Tab", target: a }), null);
});

test("modal reflects native toggles and handles open, close, backdrop, Escape, and focus return", () => {
  assert.deepEqual(api.MODAL_EVENTS, ["click", "keydown", "toggle"]);
  for (const open of [true, false]) {
    assert.deepEqual(api.modalHandle({ open }, { type: "toggle" }), { "aria-hidden": String(!open) });
  }

  const root = control("outer", { "data-open": "false" });
  const opener = control("outer", { "aria-expanded": "false" });
  const closer = control("outer");
  const backdrop = control("outer");
  const body = control("outer");
  const foreignOpener = control("inner");
  const panel = control("outer", { "aria-hidden": "true", "data-open": "false" }, {
    open: false,
    showModal() { this.open = true; this.calls.push("showModal"); },
    close() { this.open = false; this.calls.push("close"); },
  });
  let map = {
    "[data-modal-panel]": [panel],
    "[data-modal-open]": [opener, foreignOpener],
    "[data-modal-close]": [closer],
    "[data-modal-backdrop]": [backdrop],
  };
  root.querySelectorAll = (selector) => {
    assert.ok(selector in map, `unexpected selector ${selector}`);
    return map[selector];
  };

  // Closed: Escape and close click and body click are no-ops
  assert.equal(api.modalHandle(root, { type: "keydown", key: "Escape", target: panel }), null);
  assert.equal(api.modalHandle(root, { type: "click", target: closer }), null);
  assert.equal(api.modalHandle(root, { type: "click", target: body }), null);
  assert.equal(api.modalHandle(root, { type: "click", target: foreignOpener }), null);

  // Open via trigger click
  const opened = api.modalHandle(root, { type: "click", target: opener });
  assert.equal(opened["data-open"], "true");
  assert.deepEqual(opened._calls, [[panel, "showModal"]]);
  assert.equal(opened._focus, closer);
  api.applyChanges(root, opened);
  assert.equal(panel.open, true);
  assert.equal(panel.attrs.open, "");
  assert.equal(panel.attrs["aria-hidden"], "false");
  assert.equal(panel.attrs["data-open"], "true");
  assert.equal(opener.attrs["aria-expanded"], "true");
  assert.equal(closer.focused, true);

  // Already open: opener click, body click, non-Escape key, unknown event are no-ops
  assert.equal(api.modalHandle(root, { type: "click", target: opener }), null);
  assert.equal(api.modalHandle(root, { type: "click", target: body }), null);
  assert.equal(api.modalHandle(root, { type: "keydown", key: "Tab", target: closer }), null);
  assert.equal(api.modalHandle(root, { type: "focus", target: closer }), null);

  // Close via Escape restores focus to opener and calls .close()
  opener.focused = false;
  const escaped = api.modalHandle(root, { type: "keydown", key: "Escape", target: closer });
  assert.equal(escaped._preventDefault, true);
  assert.deepEqual(escaped._calls, [[panel, "close"]]);
  assert.equal(escaped._focus, opener);
  api.applyChanges(root, escaped);
  assert.equal(panel.open, false);
  assert.equal(panel.attrs.open, undefined);
  assert.equal(panel.attrs["aria-hidden"], "true");
  assert.equal(panel.attrs["data-open"], "false");
  assert.equal(opener.attrs["aria-expanded"], "false");
  assert.equal(opener.focused, true);

  // Reopen and close via close button
  api.applyChanges(root, api.modalHandle(root, { type: "click", target: opener }));
  const closedByBtn = api.modalHandle(root, { type: "click", target: closer });
  assert.equal(closedByBtn._preventDefault, false);
  api.applyChanges(root, closedByBtn);
  assert.equal(panel.open, false);

  // Reopen and close via panel backdrop (target === panel)
  api.applyChanges(root, api.modalHandle(root, { type: "click", target: opener }));
  const closedByPanel = api.modalHandle(root, { type: "click", target: panel });
  assert.equal(closedByPanel._preventDefault, false);
  api.applyChanges(root, closedByPanel);
  assert.equal(panel.open, false);

  // Non-dialog panel tracked by data-open="true" and explicit backdrop click
  panel.open = false;
  panel.attrs["data-open"] = "true";
  const closedByBackdrop = api.modalHandle(root, { type: "click", target: backdrop });
  assert.equal(closedByBackdrop["data-open"], "false");
  api.applyChanges(root, closedByBackdrop);
  assert.equal(panel.attrs["data-open"], "false");

  // Missing closer falls back to focusing panel; missing opener falls back to null focus
  map = {
    "[data-modal-panel]": [panel],
    "[data-modal-open]": [opener],
    "[data-modal-close]": [],
    "[data-modal-backdrop]": [backdrop],
  };
  const openNoCloser = api.modalHandle(root, { type: "click", target: opener });
  assert.equal(openNoCloser._focus, panel);
  api.applyChanges(root, openNoCloser);
  map["[data-modal-open]"] = [];
  const closeNoOpener = api.modalHandle(root, { type: "keydown", key: "Escape", target: panel });
  assert.equal(closeNoOpener._focus, null);
  api.applyChanges(root, closeNoOpener);

  // Missing panel returns null
  map["[data-modal-panel]"] = [];
  assert.equal(api.modalHandle(root, { type: "click", target: opener }), null);
});

test("drawer handles open, close button, backdrop click, Escape, .close(), and focus return", () => {
  assert.deepEqual(api.DRAWER_EVENTS, ["click", "keydown"]);
  const root = control("outer", { "data-open": "false" });
  const opener = control("outer", { "aria-expanded": "false" });
  const closer = control("outer");
  const backdrop = control("outer");
  const body = control("outer");
  const panel = control("outer", { "aria-hidden": "true", "data-open": "false" }, {
    open: false,
    showModal() { this.open = true; this.calls.push("showModal"); },
    close() { this.open = false; this.calls.push("close"); },
  });
  let map = {
    "[data-drawer-panel]": [panel],
    "[data-drawer-open]": [opener],
    "[data-drawer-close]": [closer],
    "[data-drawer-backdrop]": [backdrop],
  };
  root.querySelectorAll = (selector) => {
    assert.ok(selector in map, `unexpected selector ${selector}`);
    return map[selector];
  };

  assert.equal(api.drawerHandle(root, { type: "keydown", key: "Escape", target: panel }), null);
  assert.equal(api.drawerHandle(root, { type: "click", target: closer }), null);
  assert.equal(api.drawerHandle(root, { type: "click", target: body }), null);

  // Open via child inside opener
  const openerIcon = { ...control("outer"), parent: opener };
  const opened = api.drawerHandle(root, { type: "click", target: openerIcon });
  assert.equal(opened["data-open"], "true");
  assert.deepEqual(opened._calls, [[panel, "showModal"]]);
  assert.equal(opened._focus, closer);
  api.applyChanges(root, opened);
  assert.equal(panel.open, true);
  assert.equal(panel.attrs.open, "");
  assert.equal(panel.attrs["aria-hidden"], "false");
  assert.equal(panel.attrs["data-open"], "true");
  assert.equal(opener.attrs["aria-expanded"], "true");
  assert.equal(closer.focused, true);

  // Already open: opener click, body click, non-Escape key, unknown event are no-ops
  assert.equal(api.drawerHandle(root, { type: "click", target: opener }), null);
  assert.equal(api.drawerHandle(root, { type: "click", target: body }), null);
  assert.equal(api.drawerHandle(root, { type: "keydown", key: "Enter", target: closer }), null);
  assert.equal(api.drawerHandle(root, { type: "focus", target: closer }), null);

  // Close via Escape
  opener.focused = false;
  const escaped = api.drawerHandle(root, { type: "keydown", key: "Escape", target: closer });
  assert.equal(escaped._preventDefault, true);
  assert.deepEqual(escaped._calls, [[panel, "close"]]);
  assert.equal(escaped._focus, opener);
  api.applyChanges(root, escaped);
  assert.equal(panel.open, false);
  assert.equal(panel.attrs.open, undefined);
  assert.equal(panel.attrs["aria-hidden"], "true");
  assert.equal(panel.attrs["data-open"], "false");
  assert.equal(opener.attrs["aria-expanded"], "false");
  assert.equal(opener.focused, true);

  // Close via close button
  api.applyChanges(root, api.drawerHandle(root, { type: "click", target: opener }));
  const closedByBtn = api.drawerHandle(root, { type: "click", target: closer });
  assert.equal(closedByBtn._preventDefault, false);
  api.applyChanges(root, closedByBtn);
  assert.equal(panel.open, false);

  // Close via dialog backdrop click (target === panel)
  api.applyChanges(root, api.drawerHandle(root, { type: "click", target: opener }));
  const closedByDialog = api.drawerHandle(root, { type: "click", target: panel });
  assert.equal(closedByDialog._preventDefault, false);
  api.applyChanges(root, closedByDialog);
  assert.equal(panel.open, false);

  // Close via explicit [data-drawer-backdrop] on non-dialog panel (data-open="true")
  panel.open = false;
  panel.attrs["data-open"] = "true";
  const closedByBackdrop = api.drawerHandle(root, { type: "click", target: backdrop });
  assert.equal(closedByBackdrop["data-open"], "false");
  api.applyChanges(root, closedByBackdrop);
  assert.equal(panel.attrs["data-open"], "false");

  // Missing closer falls back to panel; missing opener falls back to null
  map = {
    "[data-drawer-panel]": [panel],
    "[data-drawer-open]": [opener],
    "[data-drawer-close]": [],
    "[data-drawer-backdrop]": [backdrop],
  };
  const openNoCloser = api.drawerHandle(root, { type: "click", target: opener });
  assert.equal(openNoCloser._focus, panel);
  api.applyChanges(root, openNoCloser);
  map["[data-drawer-open]"] = [];
  const closeNoOpener = api.drawerHandle(root, { type: "keydown", key: "Escape", target: panel });
  assert.equal(closeNoOpener._focus, null);
  api.applyChanges(root, closeNoOpener);

  // Missing panel returns null
  map["[data-drawer-panel]"] = [];
  assert.equal(api.drawerHandle(root, { type: "click", target: opener }), null);
});

test("dropdown opens/closes with aria-expanded, navigates arrows, selects on Enter/Space/click, and closes on Escape/focusout", () => {
  assert.deepEqual(api.DROPDOWN_EVENTS, ["click", "keydown", "focusout"]);
  const root = control("outer", { "data-open": "false" });
  const trigger = control("outer", { "aria-expanded": "false" });
  const menu = control("outer", { hidden: "", "aria-hidden": "true", "data-open": "false" });
  const a = control("outer", { "data-value": "edit" }, { textContent: " Edit " });
  const b = control("outer", {}, { textContent: " Delete " });
  const nested = control("inner");
  const outside = control("outer");
  root.children = [trigger, menu, a, b];
  let menuList = [menu];
  let triggerList = [trigger];
  let itemList = [a, b, nested];
  root.querySelectorAll = (selector) => {
    const map = { '[role="menu"]': menuList, "[data-dropdown-trigger]": triggerList };
    assert.ok(selector in map, `unexpected root selector ${selector}`);
    return map[selector];
  };
  menu.querySelectorAll = (selector) => {
    assert.equal(selector, ':scope > [role="menuitem"]:enabled');
    return itemList;
  };

  // Closed: non-trigger click, focusout, Escape, ArrowRight, item click are no-ops
  assert.equal(api.dropdownHandle(root, { type: "click", target: a }), null);
  assert.equal(api.dropdownHandle(root, { type: "focusout", target: trigger, relatedTarget: outside }), null);
  assert.equal(api.dropdownHandle(root, { type: "keydown", key: "Escape", target: trigger }), null);
  assert.equal(api.dropdownHandle(root, { type: "keydown", key: "ArrowRight", target: trigger }), null);
  assert.equal(api.dropdownHandle(root, { type: "keydown", key: "ArrowDown", target: outside }), null);
  assert.equal(api.dropdownHandle(root, { type: "hover", target: trigger }), null);

  // ArrowUp on closed trigger opens and focuses last enabled item
  const openUp = api.dropdownHandle(root, { type: "keydown", key: "ArrowUp", target: trigger });
  assert.equal(openUp["data-open"], "true");
  assert.equal(openUp._preventDefault, true);
  assert.equal(openUp._focus, b);
  api.applyChanges(root, openUp);
  assert.equal(menu.attrs.hidden, undefined);
  assert.equal(menu.attrs["aria-hidden"], "false");
  assert.equal(menu.attrs["data-open"], "true");
  assert.equal(trigger.attrs["aria-expanded"], "true");

  // Trigger click closes an open menu and returns focus to trigger
  const closeClick = api.dropdownHandle(root, { type: "click", target: trigger });
  assert.equal(closeClick["data-open"], "false");
  assert.equal(closeClick._preventDefault, false);
  assert.equal(closeClick._focus, trigger);
  api.applyChanges(root, closeClick);
  assert.equal(menu.attrs.hidden, "");
  assert.equal(menu.attrs["aria-hidden"], "true");
  assert.equal(menu.attrs["data-open"], "false");
  assert.equal(trigger.attrs["aria-expanded"], "false");

  // ArrowDown on closed trigger opens and focuses first enabled item
  const openDown = api.dropdownHandle(root, { type: "keydown", key: "ArrowDown", target: trigger });
  assert.equal(openDown._focus, a);
  assert.equal(openDown._preventDefault, true);
  api.applyChanges(root, openDown);

  // ArrowUp / ArrowDown / Home / End navigation while open
  for (const [target, key, next] of [
    [a, "ArrowUp", b],
    [b, "ArrowDown", a],
    [b, "Home", a],
    [a, "End", b],
  ]) {
    assert.deepEqual(api.dropdownHandle(root, { type: "keydown", target, key }), {
      _focus: next,
      _preventDefault: true,
    });
  }
  assert.equal(api.dropdownHandle(root, { type: "keydown", key: "Tab", target: a }), null);
  assert.equal(api.dropdownHandle(root, { type: "keydown", key: "Enter", target: nested }), null);

  // Enter selects item with data-value, closes menu, and restores focus to trigger
  const enterSelect = api.dropdownHandle(root, { type: "keydown", key: "Enter", target: a });
  assert.equal(enterSelect["data-open"], "false");
  assert.equal(enterSelect["data-selected"], "edit");
  assert.equal(enterSelect._preventDefault, true);
  assert.equal(enterSelect._focus, trigger);
  api.applyChanges(root, enterSelect);
  assert.equal(root.attrs["data-selected"], "edit");
  assert.equal(a.attrs["data-selected"], "true");
  assert.equal(b.attrs["data-selected"], "false");
  assert.equal(menu.attrs.hidden, "");
  assert.equal(menu.attrs["aria-hidden"], "true");
  assert.equal(menu.attrs["data-open"], "false");
  assert.equal(trigger.attrs["aria-expanded"], "false");

  // Trigger click opens; Space selects item without data-value (falls back to trimmed textContent)
  const clickOpen = api.dropdownHandle(root, { type: "click", target: trigger });
  assert.equal(clickOpen._focus, a);
  assert.equal(clickOpen._preventDefault, false);
  api.applyChanges(root, clickOpen);
  const spaceSelect = api.dropdownHandle(root, { type: "keydown", key: " ", target: b });
  assert.equal(spaceSelect["data-selected"], "Delete");
  assert.equal(spaceSelect._preventDefault, true);
  api.applyChanges(root, spaceSelect);
  assert.equal(root.attrs["data-selected"], "Delete");
  assert.equal(b.attrs["data-selected"], "true");
  assert.equal(a.attrs["data-selected"], "false");

  // Click selection on item
  api.applyChanges(root, api.dropdownHandle(root, { type: "click", target: trigger }));
  const clickSelect = api.dropdownHandle(root, { type: "click", target: a });
  assert.equal(clickSelect["data-selected"], "edit");
  assert.equal(clickSelect._preventDefault, false);
  api.applyChanges(root, clickSelect);

  // Escape closes open menu and returns focus to trigger
  api.applyChanges(root, api.dropdownHandle(root, { type: "click", target: trigger }));
  const escaped = api.dropdownHandle(root, { type: "keydown", key: "Escape", target: a });
  assert.equal(escaped["data-open"], "false");
  assert.equal(escaped._preventDefault, true);
  assert.equal(escaped._focus, trigger);
  api.applyChanges(root, escaped);

  // focusout inside root stays open; focusout outside or to null closes without stealing focus
  api.applyChanges(root, api.dropdownHandle(root, { type: "click", target: trigger }));
  assert.equal(api.dropdownHandle(root, { type: "focusout", target: a, relatedTarget: b }), null);
  const leftToOutside = api.dropdownHandle(root, { type: "focusout", target: a, relatedTarget: outside });
  assert.equal(leftToOutside["data-open"], "false");
  assert.equal(leftToOutside._focus, null);
  api.applyChanges(root, leftToOutside);
  api.applyChanges(root, api.dropdownHandle(root, { type: "click", target: trigger }));
  const leftToNull = api.dropdownHandle(root, { type: "focusout", target: a, relatedTarget: null });
  assert.equal(leftToNull["data-open"], "false");
  api.applyChanges(root, leftToNull);

  // Empty item list falls back to focusing menu; missing trigger falls back to null focus
  itemList = [];
  const openEmptyClick = api.dropdownHandle(root, { type: "click", target: trigger });
  assert.equal(openEmptyClick._focus, menu);
  api.applyChanges(root, openEmptyClick);
  api.applyChanges(root, api.dropdownHandle(root, { type: "keydown", key: "Escape", target: menu }));
  const openEmptyArrow = api.dropdownHandle(root, { type: "keydown", key: "ArrowDown", target: trigger });
  assert.equal(openEmptyArrow._focus, menu);
  api.applyChanges(root, openEmptyArrow);

  triggerList = [];
  itemList = [a];
  assert.equal(api.dropdownHandle(root, { type: "keydown", key: "Escape", target: a })._focus, null);
  api.applyChanges(root, api.dropdownHandle(root, { type: "keydown", key: "Escape", target: a }));
  menu.attrs["data-open"] = "true";
  assert.equal(api.dropdownHandle(root, { type: "click", target: a })._focus, null);
  triggerList = [trigger];
  // Closing by trigger click when triggerList is restored then emptied isn't needed if we test no-menu
  menuList = [];
  assert.equal(api.dropdownHandle(root, { type: "click", target: trigger }), null);
});

test("popover handles trigger toggle, closer, Escape, outside click/focusout, and native toggle", () => {
  assert.deepEqual(api.POPOVER_EVENTS, ["click", "keydown", "focusout", "toggle"]);
  const root = control("outer", { "data-open": "false" });
  const trigger = control("outer", { "aria-expanded": "false" });
  const closer = control("outer");
  const panel = control("outer", { hidden: "", "aria-hidden": "true", "data-open": "false" });
  const inside = control("outer");
  const outside = control("outer");
  root.children = [trigger, panel, closer, inside];
  let map = {
    "[data-popover-panel]": [panel],
    "[data-popover-trigger]": [trigger],
    "[data-popover-close]": [closer],
  };
  root.querySelectorAll = (selector) => {
    assert.ok(selector in map, `unexpected selector ${selector}`);
    return map[selector];
  };

  // Closed: closer, Escape, outside click, focusout, unknown event are no-ops
  assert.equal(api.popoverHandle(root, { type: "click", target: closer }), null);
  assert.equal(api.popoverHandle(root, { type: "click", target: outside }), null);
  assert.equal(api.popoverHandle(root, { type: "keydown", key: "Escape", target: trigger }), null);
  assert.equal(api.popoverHandle(root, { type: "focusout", target: trigger, relatedTarget: outside }), null);
  assert.equal(api.popoverHandle(root, { type: "mouseenter", target: trigger }), null);

  // Trigger click opens and focuses closer
  const opened = api.popoverHandle(root, { type: "click", target: trigger });
  assert.equal(opened["data-open"], "true");
  assert.equal(opened._focus, closer);
  assert.equal(opened._preventDefault, false);
  api.applyChanges(root, opened);
  assert.equal(panel.attrs.hidden, undefined);
  assert.equal(panel.attrs["aria-hidden"], "false");
  assert.equal(panel.attrs["data-open"], "true");
  assert.equal(trigger.attrs["aria-expanded"], "true");

  // Click inside or focusout inside or non-Escape key keeps popover open
  assert.equal(api.popoverHandle(root, { type: "click", target: inside }), null);
  assert.equal(api.popoverHandle(root, { type: "focusout", target: closer, relatedTarget: inside }), null);
  assert.equal(api.popoverHandle(root, { type: "keydown", key: "Tab", target: closer }), null);

  // Trigger click again toggles closed and returns focus to trigger
  const toggledOff = api.popoverHandle(root, { type: "click", target: trigger });
  assert.equal(toggledOff["data-open"], "false");
  assert.equal(toggledOff._focus, trigger);
  api.applyChanges(root, toggledOff);
  assert.equal(panel.attrs.hidden, "");
  assert.equal(panel.attrs["aria-hidden"], "true");
  assert.equal(panel.attrs["data-open"], "false");
  assert.equal(trigger.attrs["aria-expanded"], "false");

  // Reopen, close via Escape (prevents default + restores focus)
  api.applyChanges(root, api.popoverHandle(root, { type: "click", target: trigger }));
  const escaped = api.popoverHandle(root, { type: "keydown", key: "Escape", target: closer });
  assert.equal(escaped["data-open"], "false");
  assert.equal(escaped._preventDefault, true);
  assert.equal(escaped._focus, trigger);
  api.applyChanges(root, escaped);

  // Reopen, close via closer button
  api.applyChanges(root, api.popoverHandle(root, { type: "click", target: trigger }));
  const closedBtn = api.popoverHandle(root, { type: "click", target: closer });
  assert.equal(closedBtn._preventDefault, false);
  assert.equal(closedBtn._focus, trigger);
  api.applyChanges(root, closedBtn);

  // Reopen, close via outside click (does not steal focus)
  api.applyChanges(root, api.popoverHandle(root, { type: "click", target: trigger }));
  const outsideClosed = api.popoverHandle(root, { type: "click", target: outside });
  assert.equal(outsideClosed["data-open"], "false");
  assert.equal(outsideClosed._focus, null);
  api.applyChanges(root, outsideClosed);

  // Reopen, close via focusout to outside and to null
  api.applyChanges(root, api.popoverHandle(root, { type: "click", target: trigger }));
  const focusOutOutside = api.popoverHandle(root, { type: "focusout", target: closer, relatedTarget: outside });
  assert.equal(focusOutOutside["data-open"], "false");
  api.applyChanges(root, focusOutOutside);
  api.applyChanges(root, api.popoverHandle(root, { type: "click", target: trigger }));
  const focusOutNull = api.popoverHandle(root, { type: "focusout", target: closer, relatedTarget: null });
  assert.equal(focusOutNull["data-open"], "false");
  api.applyChanges(root, focusOutNull);

  // Native toggle event syncs aria-expanded and panel state
  for (const state of [true, false]) {
    panel.matches = (selector) => {
      assert.equal(selector, ":popover-open");
      return state;
    };
    const synced = api.popoverHandle(root, { type: "toggle", target: panel });
    assert.equal(synced["data-open"], String(state));
    assert.equal(synced._focus, null);
    api.applyChanges(root, synced);
    assert.equal(trigger.attrs["aria-expanded"], String(state));
    assert.equal(panel.attrs["aria-hidden"], String(!state));
  }
  delete panel.matches;
  const toggleNoMatches = api.popoverHandle(root, { type: "toggle", target: panel });
  assert.equal(toggleNoMatches["data-open"], "false");

  // Missing closer falls back to panel; missing trigger falls back to null; missing panel returns null
  map = {
    "[data-popover-panel]": [panel],
    "[data-popover-trigger]": [trigger],
    "[data-popover-close]": [],
  };
  const openPanelFocus = api.popoverHandle(root, { type: "click", target: trigger });
  assert.equal(openPanelFocus._focus, panel);
  api.applyChanges(root, openPanelFocus);
  map["[data-popover-trigger]"] = [];
  const escapeNoTrigger = api.popoverHandle(root, { type: "keydown", key: "Escape", target: panel });
  assert.equal(escapeNoTrigger._focus, null);
  api.applyChanges(root, escapeNoTrigger);
  map["[data-popover-panel]"] = [];
  assert.equal(api.popoverHandle(root, { type: "click", target: trigger }), null);
});

test("picker supports single-select, multi-select, arrow navigation, Enter/Space, count, and disabled skipping", () => {
  assert.deepEqual(api.PICKER_EVENTS, ["click", "keydown"]);
  const root = control("outer", { "data-selected-count": "0" });
  const a = control("outer", { "aria-selected": "false", tabindex: "0" });
  const b = control("outer", { "aria-selected": "false", tabindex: "-1" });
  const c = control("outer", { "aria-selected": "false", tabindex: "-1" });
  const foreign = control("inner", { "aria-selected": "false" });
  root.querySelectorAll = (selector) => {
    assert.equal(selector, '[role="option"]:not(:disabled):not([aria-disabled="true"])');
    return [a, b, c, foreign];
  };

  // Single-select: click selects one and sets data-selected-count="1"
  const clickB = api.pickerHandle(root, { type: "click", target: b });
  assert.equal(clickB["data-selected-count"], "1");
  assert.equal(clickB._preventDefault, false);
  assert.equal(clickB._focus, b);
  api.applyChanges(root, clickB);
  assert.equal(a.attrs["aria-selected"], "false");
  assert.equal(b.attrs["aria-selected"], "true");
  assert.equal(b.attrs.tabindex, "0");
  assert.equal(a.attrs.tabindex, "-1");

  // Single-select: clicking already-selected option keeps it selected (not toggled off)
  api.applyChanges(root, api.pickerHandle(root, { type: "click", target: b }));
  assert.equal(b.attrs["aria-selected"], "true");
  assert.equal(root.attrs["data-selected-count"], "1");

  // Keyboard navigation moves roving tabindex without changing selection
  for (const [target, key, dest] of [
    [a, "ArrowUp", c],
    [c, "ArrowDown", a],
    [b, "Home", a],
    [a, "End", c],
  ]) {
    const nav = api.pickerHandle(root, { type: "keydown", target, key });
    assert.equal(nav._preventDefault, true);
    assert.equal(nav._focus, dest);
    api.applyChanges(root, nav);
    assert.equal(dest.attrs.tabindex, "0");
    assert.equal(target.attrs.tabindex, "-1");
    assert.equal(b.attrs["aria-selected"], "true");
  }

  // Enter selects in single-select mode and deselects previous
  const enterC = api.pickerHandle(root, { type: "keydown", key: "Enter", target: c });
  assert.equal(enterC._preventDefault, true);
  assert.equal(enterC["data-selected-count"], "1");
  api.applyChanges(root, enterC);
  assert.equal(c.attrs["aria-selected"], "true");
  assert.equal(b.attrs["aria-selected"], "false");

  // Multi-select mode: preserves other selections and toggles targeted option
  root.attrs["aria-multiselectable"] = "true";
  const spaceA = api.pickerHandle(root, { type: "keydown", key: " ", target: a });
  assert.equal(spaceA["data-selected-count"], "2");
  assert.equal(spaceA._preventDefault, true);
  api.applyChanges(root, spaceA);
  assert.equal(a.attrs["aria-selected"], "true");
  assert.equal(c.attrs["aria-selected"], "true");
  assert.equal(b.attrs["aria-selected"], "false");

  // Toggling c off drops count from 2 to 1 while keeping a selected
  const toggleCOff = api.pickerHandle(root, { type: "click", target: c });
  assert.equal(toggleCOff["data-selected-count"], "1");
  api.applyChanges(root, toggleCOff);
  assert.equal(c.attrs["aria-selected"], "false");
  assert.equal(a.attrs["aria-selected"], "true");

  // Toggling a off drops count to 0
  api.applyChanges(root, api.pickerHandle(root, { type: "click", target: a }));
  assert.equal(root.attrs["data-selected-count"], "0");

  // Ignores foreign option, non-option click, and unrelated key
  assert.equal(api.pickerHandle(root, { type: "click", target: foreign }), null);
  assert.equal(api.pickerHandle(root, { type: "keydown", key: "Tab", target: a }), null);
  assert.equal(api.pickerHandle(root, { type: "keydown", key: "Enter", target: foreign }), null);
});

test("selection-bar syncs row checkboxes, select-all/indeterminate, clear button, count, and auto-hide", () => {
  assert.deepEqual(api.SELECTION_BAR_EVENTS, ["change", "click"]);
  const root = control("outer", { "data-selected-count": "0" });
  const selectAll = control("outer", { "aria-checked": "false" }, { checked: false, indeterminate: false });
  const r1 = control("outer", {}, { checked: false });
  const r2 = control("outer", {}, { checked: false });
  const clearBtn = control("outer");
  const toolbar = control("outer", { hidden: "", "aria-hidden": "true", "data-open": "false" });
  const counter = control("outer", {}, { textContent: "0" });
  const foreignRow = control("inner", {}, { checked: true });
  let rows = [r1, r2, foreignRow];
  const map = () => ({
    "[data-select-row]:enabled": rows,
    "[data-select-all]": [selectAll],
    "[data-selection-clear]": [clearBtn],
    "[data-selection-toolbar]": [toolbar],
    "[data-selection-count]": [counter],
  });
  root.querySelectorAll = (selector) => {
    const table = map();
    assert.ok(selector in table, `unexpected selector ${selector}`);
    return table[selector];
  };

  // Row 1 checked -> count 1, indeterminate=true, aria-checked="mixed", toolbar shown
  r1.checked = true;
  api.applyChanges(root, api.selectionBarHandle(root, { type: "change", target: r1 }));
  assert.equal(root.attrs["data-selected-count"], "1");
  assert.equal(counter.textContent, "1");
  assert.equal(selectAll.checked, false);
  assert.equal(selectAll.indeterminate, true);
  assert.equal(selectAll.attrs["aria-checked"], "mixed");
  assert.equal(toolbar.attrs.hidden, undefined);
  assert.equal(toolbar.attrs["aria-hidden"], "false");
  assert.equal(toolbar.attrs["data-open"], "true");

  // Row 2 checked -> count 2, checked=true, indeterminate=false, aria-checked="true"
  r2.checked = true;
  api.applyChanges(root, api.selectionBarHandle(root, { type: "change", target: r2 }));
  assert.equal(root.attrs["data-selected-count"], "2");
  assert.equal(counter.textContent, "2");
  assert.equal(selectAll.checked, true);
  assert.equal(selectAll.indeterminate, false);
  assert.equal(selectAll.attrs["aria-checked"], "true");

  // Clear button click -> count 0, all rows unchecked, toolbar auto-hidden
  api.applyChanges(root, api.selectionBarHandle(root, { type: "click", target: clearBtn }));
  assert.equal(root.attrs["data-selected-count"], "0");
  assert.equal(counter.textContent, "0");
  assert.equal(r1.checked, false);
  assert.equal(r2.checked, false);
  assert.equal(selectAll.checked, false);
  assert.equal(selectAll.indeterminate, false);
  assert.equal(selectAll.attrs["aria-checked"], "false");
  assert.equal(toolbar.attrs.hidden, "");
  assert.equal(toolbar.attrs["aria-hidden"], "true");
  assert.equal(toolbar.attrs["data-open"], "false");

  // Select-all checked -> all rows checked, count 2
  selectAll.checked = true;
  api.applyChanges(root, api.selectionBarHandle(root, { type: "change", target: selectAll }));
  assert.equal(r1.checked, true);
  assert.equal(r2.checked, true);
  assert.equal(root.attrs["data-selected-count"], "2");
  assert.equal(toolbar.attrs.hidden, undefined);

  // Select-all unchecked -> all rows unchecked, count 0, toolbar hidden
  selectAll.checked = false;
  api.applyChanges(root, api.selectionBarHandle(root, { type: "change", target: selectAll }));
  assert.equal(r1.checked, false);
  assert.equal(r2.checked, false);
  assert.equal(root.attrs["data-selected-count"], "0");
  assert.equal(toolbar.attrs.hidden, "");

  // Single-row list: checking the sole row marks selectAll checked (total === 1 > 0)
  rows = [r1];
  r1.checked = true;
  api.applyChanges(root, api.selectionBarHandle(root, { type: "change", target: r1 }));
  assert.equal(selectAll.checked, true);
  assert.equal(selectAll.indeterminate, false);
  assert.equal(selectAll.attrs["aria-checked"], "true");

  // Empty row list: selectAll stays unchecked (total === 0 must not yield all === true)
  rows = [];
  api.applyChanges(root, api.selectionBarHandle(root, { type: "click", target: clearBtn }));
  assert.equal(selectAll.checked, false);
  assert.equal(selectAll.attrs["aria-checked"], "false");

  // Unrelated events return null
  assert.equal(api.selectionBarHandle(root, { type: "click", target: r1 }), null);
  assert.equal(api.selectionBarHandle(root, { type: "change", target: foreignRow }), null);
  assert.equal(api.selectionBarHandle(root, { type: "keydown", target: clearBtn }), null);
});

test("notice-band dismisses notices, updates remaining count, shows empty state, and shifts focus", () => {
  assert.deepEqual(api.NOTICE_BAND_EVENTS, ["click"]);
  const root = control("outer", { "data-remaining-count": "3" });
  const btn1 = control("outer");
  const btn2 = control("outer");
  const btn3 = control("outer");
  const n1 = control("outer", {}, { children: [btn1] });
  const n2 = control("outer", {}, { children: [btn2] });
  const n3 = control("outer", {}, { children: [btn3] });
  n1.querySelectorAll = (s) => (s === "[data-notice-dismiss]" ? [btn1] : []);
  n2.querySelectorAll = (s) => (s === "[data-notice-dismiss]" ? [btn2] : []);
  n3.querySelectorAll = (s) => (s === "[data-notice-dismiss]" ? [btn3] : []);
  const empty = control("outer", { hidden: "" });
  const counter = control("outer", {}, { textContent: "3" });
  const orphanBtn = control("outer");
  const map = {
    "[data-notice-dismiss]": [btn1, btn2, btn3, orphanBtn],
    "[data-notice]": [n1, n2, n3],
    "[data-notice-empty]": [empty],
    "[data-notice-count]": [counter],
  };
  root.querySelectorAll = (selector) => {
    assert.ok(selector in map, `unexpected selector ${selector}`);
    return map[selector];
  };

  // Dismiss n1 -> 2 remaining, empty stays hidden, focus shifts to btn2 (first remaining)
  const d1 = api.noticeBandHandle(root, { type: "click", target: { ...control("outer"), parent: btn1 } });
  assert.equal(d1["data-remaining-count"], "2");
  assert.equal(d1["data-empty"], "false");
  assert.equal(d1._focus, btn2);
  api.applyChanges(root, d1);
  assert.equal(n1.attrs.hidden, "");
  assert.equal(n1.attrs["data-dismissed"], "true");
  assert.equal(empty.attrs.hidden, "");
  assert.equal(counter.textContent, "2");
  assert.equal(btn2.focused, true);

  // Dismiss n2 -> 1 remaining (n1 already dismissed is excluded), focus shifts to btn3
  const d2 = api.noticeBandHandle(root, { type: "click", target: btn2 });
  assert.equal(d2["data-remaining-count"], "1");
  assert.equal(d2["data-empty"], "false");
  assert.equal(d2._focus, btn3);
  api.applyChanges(root, d2);
  assert.equal(n2.attrs["data-dismissed"], "true");
  assert.equal(empty.attrs.hidden, "");
  assert.equal(counter.textContent, "1");

  // Dismiss n3 -> 0 remaining, empty state revealed, focus null
  const d3 = api.noticeBandHandle(root, { type: "click", target: btn3 });
  assert.equal(d3["data-remaining-count"], "0");
  assert.equal(d3["data-empty"], "true");
  assert.equal(d3._focus, null);
  api.applyChanges(root, d3);
  assert.equal(n3.attrs["data-dismissed"], "true");
  assert.equal(empty.attrs.hidden, undefined);
  assert.equal(counter.textContent, "0");

  // Unrelated click or dismiss button outside any notice returns null
  assert.equal(api.noticeBandHandle(root, { type: "click", target: root }), null);
  assert.equal(api.noticeBandHandle(root, { type: "click", target: orphanBtn }), null);
});

test("inline-toggle toggles aria-pressed and data-state on click, Enter, and Space", () => {
  assert.deepEqual(api.INLINE_TOGGLE_EVENTS, ["click", "keydown"]);
  const btn = control("outer", { "aria-pressed": "false", "data-state": "off" });
  assert.equal(api.inlineTogglePressed(btn), true);
  assert.equal(api.inlineTogglePressed(control("outer")), true);

  const clickOn = api.inlineToggleHandle(btn, { type: "click" });
  assert.deepEqual(clickOn, { "aria-pressed": "true", "data-state": "on", _preventDefault: false });
  api.applyChanges(btn, clickOn);
  assert.equal(api.inlineTogglePressed(btn), false);

  const enterOff = api.inlineToggleHandle(btn, { type: "keydown", key: "Enter" });
  assert.deepEqual(enterOff, { "aria-pressed": "false", "data-state": "off", _preventDefault: true });
  api.applyChanges(btn, enterOff);

  const spaceOn = api.inlineToggleHandle(btn, { type: "keydown", key: " " });
  assert.deepEqual(spaceOn, { "aria-pressed": "true", "data-state": "on", _preventDefault: true });
  api.applyChanges(btn, spaceOn);

  assert.equal(api.inlineToggleHandle(btn, { type: "keydown", key: "Escape" }), null);
});

test("tooltip handles mouseenter, mouseleave, focusin, focusout, and Escape", () => {
  assert.deepEqual(api.TOOLTIP_EVENTS, ["mouseenter", "mouseleave", "focusin", "focusout", "keydown"]);
  const root = control("outer", { "data-open": "false" });
  const trigger = control("outer");
  const panel = control("outer", { "aria-hidden": "true", "data-open": "false" });
  const outside = control("outer");
  root.children = [trigger, panel];
  let panels = [panel];
  root.querySelectorAll = (selector) => {
    assert.equal(selector, '[role="tooltip"]');
    return panels;
  };

  // Closed: Escape and unknown event are no-ops
  assert.equal(api.tooltipHandle(root, { type: "keydown", key: "Escape", target: trigger }), null);
  assert.equal(api.tooltipHandle(root, { type: "click", target: trigger }), null);

  // mouseenter opens
  const entered = api.tooltipHandle(root, { type: "mouseenter", target: trigger });
  assert.equal(entered["data-open"], "true");
  assert.equal(entered._preventDefault, false);
  api.applyChanges(root, entered);
  assert.equal(panel.attrs["aria-hidden"], "false");
  assert.equal(panel.attrs["data-open"], "true");

  // mouseleave closes
  const left = api.tooltipHandle(root, { type: "mouseleave", target: trigger });
  assert.equal(left["data-open"], "false");
  assert.equal(left._preventDefault, false);
  api.applyChanges(root, left);
  assert.equal(panel.attrs["aria-hidden"], "true");
  assert.equal(panel.attrs["data-open"], "false");

  // focusin opens; focusout inside root stays open; focusout outside or null closes
  api.applyChanges(root, api.tooltipHandle(root, { type: "focusin", target: trigger }));
  assert.equal(panel.attrs["data-open"], "true");
  assert.equal(api.tooltipHandle(root, { type: "focusout", target: trigger, relatedTarget: panel }), null);
  api.applyChanges(root, api.tooltipHandle(root, { type: "focusout", target: trigger, relatedTarget: outside }));
  assert.equal(panel.attrs["data-open"], "false");
  api.applyChanges(root, api.tooltipHandle(root, { type: "focusin", target: trigger }));
  api.applyChanges(root, api.tooltipHandle(root, { type: "focusout", target: trigger, relatedTarget: null }));
  assert.equal(panel.attrs["data-open"], "false");

  // Escape while open closes with preventDefault; other keys are no-ops
  api.applyChanges(root, api.tooltipHandle(root, { type: "focusin", target: trigger }));
  assert.equal(api.tooltipHandle(root, { type: "keydown", key: "Tab", target: trigger }), null);
  const escaped = api.tooltipHandle(root, { type: "keydown", key: "Escape", target: trigger });
  assert.equal(escaped["data-open"], "false");
  assert.equal(escaped._preventDefault, true);
  api.applyChanges(root, escaped);
  assert.equal(panel.attrs["aria-hidden"], "true");

  // Missing tooltip panel returns null
  panels = [];
  assert.equal(api.tooltipHandle(root, { type: "mouseenter", target: trigger }), null);
});
