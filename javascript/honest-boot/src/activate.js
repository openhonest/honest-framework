// honest-boot: one activation pass over a root (spec §4, steps 4-7 composed). Scan the root for declared
// elements, load fresh modules, init available modules against the root, and emit one classify event per resolved
// element. Every boundary is injected via deps — query (DOM read), importer (network), emit (observe
// sink) — and the already-loaded set is threaded through, so activate holds no hidden state. The real
// bootstrap calls this on load and again on each honest.bridge mutation (an HTMX swap).
import { scan } from "./scan.js";
import { readConfig } from "./read.js";
import { loadModules, initModule } from "./load.js";

export async function activate(root, deps) {
  const querySubtree = (selector) => {
    const descendants = deps.query(root, selector);
    return root.matches?.(selector) ? [...new Set([root, ...descendants])] : descendants;
  };
  const { elements, needed } = scan(querySubtree, deps.vocabulary);
  const { loaded, fresh } = await loadModules(needed, deps.importer, deps.loaded);
  for (const name of needed) {
    const module = Object.hasOwn(fresh, name) ? fresh[name] : deps.modules?.get(name);
    for (const available of [module].filter((candidate) => candidate !== undefined)) {
      initModule(available, root);
    }
  }
  for (const [name, module] of Object.entries(fresh)) {
    deps.modules?.set(name, module);
  }
  for (const element of elements) {
    for (const config of [readConfig(element, deps.vocabulary)].filter(Boolean)) {
      deps.emit(element, config);
    }
  }
  for (const emitRendered of [deps.emitRendered].filter(Boolean)) {
    for (const component of querySubtree("[data-component]")) {
      emitRendered(component, {
        event_type: "hf.component.rendered",
        payload: { component: component.getAttribute("data-component") },
      });
    }
  }
  return loaded;
}
