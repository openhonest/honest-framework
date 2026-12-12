import { mergeTokenContracts, scopeCss, tokenContractViolations } from "./style.js";

// Each descriptor supplies the discovered package's manifest, CSS source, and register(host) door.
// The host owns the mounted block registry and mounts styles. Each successful acquisition transfers
// its teardown to the caller.
export function registerOrganisms(organisms, host) {
  const tokens = mergeTokenContracts(organisms.map(({ manifest }) => manifest));
  const violations = organisms.flatMap(({ manifest, css }) => tokenContractViolations(manifest, css));
  for (const invalid of [violations].filter((errors) => errors.length > 0)) {
    throw new Error(invalid.join("\n"));
  }

  const blocks = organisms.map(({ manifest }) => manifest.block);
  for (const duplicate of blocks.filter((block) => host.mountedBlocks.has(block))) {
    throw new Error(`BEM block ${duplicate} is already registered`);
  }
  using resources = new DisposableStack();
  for (const block of blocks) {
    host.mountedBlocks.add(block);
    resources.defer(() => host.mountedBlocks.delete(block));
  }
  for (const { manifest, css, register } of organisms) {
    resources.defer(host.mountStyle(manifest.block, scopeCss(css, manifest.block)));
    resources.defer(register(host));
  }
  const mounted = resources.move();
  return { tokens, unmount: () => mounted.dispose() };
}
