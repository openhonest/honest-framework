// Real DOM and CSS controls for component ownership and all 12 interactive primitives.
// CI installs Playwright through honest-DOM; local environments fall back to global Playwright + installed Chrome/Brave.
import { interactive } from "./interactive.mjs";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";

function loadChromium() {
  const candidates = [
    [new URL("../../honest-dom/package.json", import.meta.url), "playwright-core"],
    [import.meta.url, "playwright-core"],
    [import.meta.url, "playwright"],
    ["/opt/homebrew/lib/node_modules/", "playwright"],
    ["/opt/homebrew/lib/node_modules/", "playwright-core"],
  ];
  for (const [base, pkg] of candidates) {
    try {
      return createRequire(base)(pkg).chromium;
    } catch {
      // Try next candidate.
    }
  }
  throw new Error("Could not resolve playwright or playwright-core");
}

function findExecutablePath() {
  if (process.env.HONEST_COMPONENTS_CHROMIUM) return process.env.HONEST_COMPONENTS_CHROMIUM;
  const known = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
  ];
  return known.find((path) => existsSync(path));
}

const chromium = loadChromium();
const server = createServer(async (request, response) => {
  const path = new URL(request.url, "http://localhost").pathname;
  if (path === "/") {
    response.setHeader("Content-Type", "text/html");
    response.end("<!doctype html><title>Components conformance</title>");
    return;
  }
  if (!/^\/src\/[a-z-]+\.(?:js|json)$/.test(path)) {
    response.writeHead(404).end();
    return;
  }
  try {
    const body = await readFile(new URL(`..${path}`, import.meta.url));
    response.setHeader("Content-Type", path.endsWith(".json") ? "application/json" : "text/javascript");
    response.end(body);
  } catch {
    response.writeHead(404).end();
  }
});
await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
let browser;
try {
  const executablePath = findExecutablePath();
  browser = await chromium.launch({ headless: true, ...(executablePath ? { executablePath } : {}) });
  const page = await browser.newPage();
  await page.goto(`http://127.0.0.1:${server.address().port}`);
  const observed = await page.evaluate(async () => {
    const { registerOrganisms, scan, scopeCss } = await import("/src/index.js");
    document.body.innerHTML = `
      <section id="outside"><div class="card-extra row" id="foreign"></div></section>
      <div class="card" data-component="card" id="outer">
        <button hc-switch id="own"></button>
        <div class="card-extra row" data-label="a,b" id="inside"></div>
        <section data-component="card" id="inner" hc-switch><button hc-switch id="nested"></button></section>
      </div>
      <div id="sibling"></div>`;
    const outer = document.getElementById("outer");
    const inner = document.getElementById("inner");
    const calls = [];
    const bus = { onEvent: (element) => { calls.push(element.id); return () => {}; } };
    const rescan = (root) => scan(root, bus, "[hc-switch]", ["click"], () => null);
    rescan(outer);
    const outerCalls = [...calls];
    const deferred = ["inner", "nested"].map((id) => !document.getElementById(id).hasAttribute("hc-enhanced"));
    rescan(inner);
    rescan(outer);
    const style = document.createElement("style");
    style.textContent = scopeCss(
      "@layer component; .card-extra, :is(.row, [data-label='a,b']) { --result: yes } " +
      ".card + #sibling { --escaped: yes } body:has(.card) #foreign { --escaped: yes } " +
      "@layer component { .card-extra { --layer: yes } }",
      "card",
    );
    document.head.append(style);
    const value = (id, token) => getComputedStyle(document.getElementById(id)).getPropertyValue(token).trim();
    const mounted = registerOrganisms([{
      manifest: { block: "card", tokens: {} },
      css: ".row { --mounted: yes }",
      register() {
        outer.dataset.registered = "yes";
        return () => { delete outer.dataset.registered; };
      },
    }], {
      mountedBlocks: new Set(),
      mountStyle(block, css) {
        const sheet = document.createElement("style");
        sheet.dataset.block = block;
        sheet.textContent = css;
        document.head.append(sheet);
        return () => sheet.remove();
      },
    });
    const beforeUnmount = [outer.dataset.registered, value("inside", "--mounted"), value("foreign", "--mounted")];
    mounted.unmount();
    const afterUnmount = [outer.getAttribute("data-registered"), value("inside", "--mounted")];
    return {
      outerCalls, deferred, calls, beforeUnmount, afterUnmount,
      inside: value("inside", "--result"), outside: value("foreign", "--result"),
      sibling: value("sibling", "--escaped"), compoundGlobal: value("foreign", "--escaped"),
      insideLayer: value("inside", "--layer"), outsideLayer: value("foreign", "--layer"),
    };
  });
  assert.deepEqual(observed, {
    outerCalls: ["own"], deferred: [true, true], calls: ["own", "inner", "nested"],
    beforeUnmount: ["yes", "yes", ""], afterUnmount: [null, ""],
    inside: "yes", outside: "", sibling: "", compoundGlobal: "", insideLayer: "yes", outsideLayer: "",
  });
  console.log("e2e: passed — nested ownership and CSS namespace enforcement in Chromium.");
  await interactive(page);
} finally {
  await browser?.close();
  server.close();
}
