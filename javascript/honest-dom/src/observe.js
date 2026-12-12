// observe / on (honest-DOM spec §2.3-2.4): watch the DOM for state changes. The shared MutationObserver,
// the event-delegation listeners, and the animation-frame scheduler belong to the injected bus.
// Each subscription accumulates only the affected keys until that frame reads the current DOM.
import { collect } from "./collect.js";

// Which event delegates a read shortcut's changes (§2.3): value on input, checked on change. Any other
// read (including a custom extractor) is undefined here and falls to the shared MutationObserver; a
// watch override on the entry forces a specific event instead.
const EVENT_FOR_READ = { value: "input", checked: "change" };

export function on(callback, bus) {
  return bus.onMutation(callback);
}

function matchesMutation(record, selector, elements) {
  return elements.some((element) => element.contains(record.target))
    || [...record.addedNodes, ...record.removedNodes].some((node) =>
      node.matches?.(selector) || node.querySelector?.(selector));
}

export function observe(manifest, callback, bus, query) {
  const pending = new Set();
  const unsubscribes = Object.keys(manifest).map((key) => {
    const entry = manifest[key];
    const eventType = entry.watch ?? EVENT_FOR_READ[entry.read];
    const notify = (affected) => {
      for (const changed of [key].filter(() => affected)) {
        const idle = pending.size === 0;
        pending.add(changed);
        for (const scheduler of [bus].filter(() => idle)) {
          scheduler.schedule(() => {
            const changedKeys = [...pending];
            pending.clear();
            for (const keys of [changedKeys].filter((names) => names.length > 0)) {
              callback(collect(manifest, query), keys);
            }
          });
        }
      }
    };
    return eventType === undefined
      ? bus.onMutation((records) => {
        const elements = query(entry.selector);
        notify(records.some((record) => matchesMutation(record, entry.selector, elements)));
      })
      : bus.onEvent(eventType, (event) =>
        notify(query(entry.selector).some((element) => element.contains(event.target))));
  });
  return () => {
    pending.clear();
    unsubscribes.forEach((unsub) => unsub());
  };
}
