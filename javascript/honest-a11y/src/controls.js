const PRESSED_STATES = Object.freeze({ true: 'true', false: 'false', mixed: 'mixed', none: '' });

export function _no_match_pressed(pressed) {
  return Object.freeze({
    code: 'pressed_invalid',
    message: `patchButtonA11y: expected pressed in [${Object.keys(PRESSED_STATES).join(', ')}], received ${String(pressed)}`,
  });
}

export function _buildInformativeImage(alt, describedBy) {
  const cleanAlt = String(alt).trim();
  const cleanDesc = String(describedBy).trim();
  return cleanAlt.length > 0
    ? Object.freeze({ alt: cleanAlt, 'aria-describedby': cleanDesc })
    : Object.freeze({ code: 'missing_alt', message: 'patchImageA11y: expected non-empty alt text for informative image, received empty' });
}

export function patchImageA11y(alt, decorative, describedBy) {
  return Boolean(decorative)
    ? Object.freeze({ alt: '', 'aria-hidden': 'true', role: 'presentation' })
    : _buildInformativeImage(alt, describedBy);
}

export function patchButtonA11y(pressed, loading, nativeButton) {
  const busy = Boolean(loading) ? 'true' : 'false';
  const role = Boolean(nativeButton) ? '' : 'button';
  const tabindex = Boolean(nativeButton) ? '' : '0';
  return Object.hasOwn(PRESSED_STATES, pressed)
    ? Object.freeze({ 'aria-pressed': PRESSED_STATES[pressed], 'aria-busy': busy, 'aria-disabled': busy, role, tabindex })
    : _no_match_pressed(pressed);
}

export function patchFieldA11y(required, invalid, describedBy, errorId, currentLen, maxLen) {
  const reqStr = Boolean(required) ? 'true' : 'false';
  const invStr = Boolean(invalid) ? 'true' : 'false';
  const descStr = String(describedBy).trim();
  const errStr = Boolean(invalid) ? String(errorId).trim() : '';
  const countStr = Number(maxLen) > 0 ? `${Number(currentLen)} of ${Number(maxLen)} characters` : '';
  return Object.freeze({
    'aria-required': reqStr,
    'aria-invalid': invStr,
    'aria-describedby': descStr,
    'aria-errormessage': errStr,
    charCountText: countStr,
  });
}
