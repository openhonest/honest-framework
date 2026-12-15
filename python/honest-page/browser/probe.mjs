// Run against the actual Page ASGI app with the pinned HTMX asset supplied through HTMX_JS.
// Browser tooling comes from honest-DOM, the same Playwright install used by the JS gates.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";

const { chromium } = createRequire(new URL("../../../javascript/honest-dom/package.json", import.meta.url))("playwright-core");
const htmx = await readFile(process.env.HTMX_JS, "utf8");
const browser = await chromium.launch({
  headless: true,
  executablePath: process.env.HONEST_PAGE_CHROMIUM,
});
try {
  const page = await browser.newPage();
  await page.route("https://unpkg.com/htmx.org@2.0.4/dist/htmx.min.js", (route) =>
    route.fulfill({ body: htmx, contentType: "text/javascript" }));
  // This probe concerns the HTMX request path. Keep notification transport inert.
  await page.route("https://unpkg.com/htmx-ext-sse@2.2.2/sse.js", (route) =>
    route.fulfill({ body: "", contentType: "text/javascript" }));
  const domx = page.waitForResponse((response) => new URL(response.url()).pathname === "/static/domx.js");
  await page.goto(process.argv[2]);
  assert.equal((await domx).status(), 200, "Page must serve the browser entry");
  assert.deepEqual(await page.evaluate(() => globalThis.appManifest), {
    search: { selector: "#search-input", read: "value" },
  });

  const results = await page.evaluate(async () => {
    const fixture = document.createElement("div");
    fixture.innerHTML = `
      <input id="page-state" value="al">
      <button id="page-scope"></button>
      <section dx-manifest="scopedManifest">
        <input id="scoped-state" value="ga">
        <button id="child-scope"></button>
      </section>
      <div id="probe-result"></div>`;
    document.body.append(fixture);
    globalThis.appManifest = { search: { selector: "#page-state", read: "value" } };
    globalThis.scopedManifest = { search: { selector: "#scoped-state", read: "value" } };
    const target = document.querySelector("#probe-result");
    const output = [];
    for (const id of ["page-scope", "child-scope"]) {
      await globalThis.htmx.ajax("GET", "/search?search=be", {
        source: document.getElementById(id), target, swap: "innerHTML",
      });
      output.push(target.textContent.trim());
    }
    return output;
  });
  assert.deepEqual(results, ["alpha", "gamma"]);
  console.log("Page domx: real HTMX GET uses the published root and nearest child manifests.");
} finally {
  await browser.close();
}
