const LIVE_PRIORITIES = Object.freeze({ polite: 'polite', assertive: 'assertive', off: 'off' });
const LIVE_MODES = Object.freeze({ status: 'status', alert: 'alert', log: 'log', none: '' });

export function _no_match_live_priority(priority) {
  return Object.freeze({
    code: 'live_priority_invalid',
    message: `patchLiveRegion: expected priority in [${Object.keys(LIVE_PRIORITIES).join(', ')}], received ${String(priority)}`,
  });
}

export function _no_match_live_mode(mode) {
  return Object.freeze({
    code: 'live_mode_invalid',
    message: `patchLiveRegion: expected mode in [${Object.keys(LIVE_MODES).join(', ')}], received ${String(mode)}`,
  });
}

export function _resolveLiveRegion(priority, mode, atomic) {
  const atomicStr = Boolean(atomic) ? 'true' : 'false';
  return Object.hasOwn(LIVE_MODES, mode)
    ? Object.freeze({
        'aria-live': LIVE_PRIORITIES[priority],
        'aria-atomic': atomicStr,
        role: LIVE_MODES[mode],
      })
    : _no_match_live_mode(mode);
}

export function patchLiveRegion(priority, mode, atomic) {
  return Object.hasOwn(LIVE_PRIORITIES, priority)
    ? _resolveLiveRegion(priority, mode, atomic)
    : _no_match_live_priority(priority);
}
