// honest-boot: the lifecycle orchestrator (spec §4, step 6). Activate once on start, then re-activate on
// each shared-observer event, scoped to the changed subtree (an HTMX swap). The observer subscription is
// injected (honest.bridge in the browser), so each boot owns its activation queue and is unit-testable with a
// stand-in subscribe; the real browser wiring — the observer, the DOM query, dynamic import, the emit
// sink — lives in the composition root (the page) and is covered by the Playwright suite.
import { activate } from "./activate.js";

export function boot(root, deps) {
  let loaded = deps.loaded;
  const modules = new Map();
  let pending = Promise.resolve();

  const enqueue = (target) => {
    const run = async () => {
      loaded = await activate(target, { ...deps, loaded, modules });
      return loaded;
    };
    pending = pending.then(run, run);
    return pending;
  };

  const initial = enqueue(root);
  deps.subscribe(enqueue);
  return initial;
}
