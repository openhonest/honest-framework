import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import * as api from "../src/index.js";

test("the behavior vocabulary resolves to public handlers and subscriptions", () => {
  const manifest = JSON.parse(readFileSync(new URL("../manifest.json", import.meta.url)));
  assert.deepEqual(manifest.behaviors, ["switch", "accordion", "tabs", "modal", "dropdown"]);
  for (const name of manifest.behaviors) {
    assert.equal(typeof api[name === "switch" ? "handle" : name + "Handle"], "function");
    assert.ok(api[name.toUpperCase() + "_EVENTS"].length);
  }
});

function control(owner, attrs = {}) {
  return {
    attrs,
    focused: false,
    closest(selector) {
      assert.equal(selector, "[data-component]");
      return owner;
    },
    contains(target) {
      return target === this || target.parent === this;
    },
    getAttribute(name) {
      return attrs[name] ?? null;
    },
    setAttribute(name, value) {
      attrs[name] = value;
    },
    removeAttribute(name) {
      delete attrs[name];
    },
    focus() {
      this.focused = true;
    },
  };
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

test("modal reflects native opens and closes", () => {
  assert.deepEqual(api.MODAL_EVENTS, ["toggle"]);
  for (const open of [true, false]) {
    assert.deepEqual(api.modalHandle({ open }, { type: "toggle" }), { "aria-hidden": String(!open) });
  }
});

test("dropdown mirrors native light dismiss and supports menu navigation", () => {
  assert.deepEqual(api.DROPDOWN_EVENTS, ["toggle", "keydown"]);
  const menu = control(null);
  const a = control(null),
    b = control(null),
    nested = control("other");
  menu.querySelectorAll = (selector) => {
    assert.equal(selector, ':scope > [role="menuitem"]:enabled');
    return [a, b, nested];
  };
  for (const open of [true, false]) {
    menu.matches = (selector) => {
      assert.equal(selector, ":popover-open");
      return open;
    };
    assert.deepEqual(api.dropdownHandle(menu, { type: "toggle" }), { "aria-hidden": String(!open) });
  }
  for (const [target, key, next] of [
    [a, "ArrowUp", b],
    [b, "ArrowDown", a],
    [b, "Home", a],
    [a, "End", b],
  ]) {
    assert.deepEqual(api.dropdownHandle(menu, { type: "keydown", target, key }), {
      _focus: next,
      _preventDefault: true,
    });
  }
  for (const [target, key] of [
    [nested, "ArrowDown"],
    [a, "Tab"],
    [a, "ArrowRight"],
  ]) {
    assert.equal(api.dropdownHandle(menu, { type: "keydown", target, key }), null);
  }
});
