import { registerExtension } from "../../../javascript/honest-dom/src/htmx.js";

registerExtension(globalThis.htmx, {
  resolveManifest(name) {
    const resolve = {
      true: () => globalThis[name],
      false: () => { throw new Error(`No global manifest named ${name}`); },
    };
    return resolve[Object.hasOwn(globalThis, name)]();
  },
  query(selector) {
    return Array.from(document.querySelectorAll(selector));
  },
});
