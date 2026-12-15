import assert from "node:assert/strict";

export async function interactive(page) {
  await page.evaluate(async () => {
    const api = await import("/src/index.js");
    document.body.innerHTML = `
      <section hc-tabs>
        <div role="tablist">
          <button id="first" role="tab" aria-selected="true" aria-controls="one">First</button>
          <button disabled role="tab">Unavailable</button>
          <button id="last" role="tab" aria-selected="false" aria-controls="two" tabindex="-1"><span>Last</span></button>
        </div>
        <div role="tabpanel" id="two" hidden>Second panel</div>
        <div role="tabpanel" id="one">First panel</div>
      </section>
      <button id="open" commandfor="dialog" command="show-modal">Open</button>
      <dialog id="dialog" hc-modal closedby="any" aria-label="Example">
        <button id="close" commandfor="dialog" command="close">Close</button>
      </dialog>
      <button id="trigger" popovertarget="menu" aria-haspopup="menu">Menu</button>
      <div hc-dropdown id="menu" popover role="menu">
        <button role="menuitem" autofocus id="start">Start</button>
        <button role="menuitem" disabled>Unavailable</button>
        <button role="menuitem" id="end">End</button>
      </div>`;
    const bus = {
      onEvent(el, type, handler) {
        el.addEventListener(type, handler);
        return () => el.removeEventListener(type, handler);
      },
    };
    const enhance = () => ["tabs", "modal", "dropdown"].flatMap(name =>
      api.scan(document, bus, "[hc-" + name + "]", api[name.toUpperCase() + "_EVENTS"], api[name + "Handle"]));
    const stops = enhance();
    if (stops.length !== 3 || enhance().length) throw new Error("Unexpected subscription count");
    window.teardown = () => stops.forEach(stop => stop());
  });

  const focus = async id => assert.equal(await page.evaluate(() => document.activeElement.id), id);
  const visibility = async (id, visible) => {
    await page.waitForSelector(`#${id}[aria-hidden="${!visible}"]`, { state: "attached", timeout: 3000 });
    assert.equal(await page.isVisible("#" + id), visible);
  };
  await page.click("#last span");
  await focus("last");
  assert.equal(await page.isVisible("#two"), true);
  assert.equal(await page.isVisible("#one"), false);
  await page.keyboard.press("ArrowRight");
  await focus("first");
  await page.keyboard.press("ArrowRight");
  await focus("last");
  assert.equal(await page.getAttribute("#last", "aria-selected"), "true");

  await page.click("#open");
  await visibility("dialog", true);
  await focus("close");
  await page.keyboard.press("Escape");
  await visibility("dialog", false);
  await focus("open");
  await page.keyboard.press("Enter");
  await visibility("dialog", true);
  await page.click("#close");
  await visibility("dialog", false);

  await page.click("#trigger");
  await visibility("menu", true);
  await focus("start");
  await page.keyboard.press("ArrowDown");
  await focus("end");
  await page.keyboard.press("Escape");
  await visibility("menu", false);
  await focus("trigger");
  await page.keyboard.press("Space");
  await visibility("menu", true);
  await page.click("#first");
  await visibility("menu", false);
  await page.evaluate(() => window.teardown());
  assert.equal(await page.locator("[hc-enhanced]").count(), 0);
  await page.click("#last");
  assert.equal(await page.isVisible("#one"), true);
  console.log("e2e: passed — tabs, modal, dropdown and teardown in Chromium.");
}
