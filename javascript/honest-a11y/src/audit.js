const AUDIT_RULES = Object.freeze({
  img: (attrs) => (Boolean(attrs.decorative) || String(attrs.alt).trim().length > 0) ? Object.freeze({ valid: true, severity: 'none', code: 'ok', detail: 'img accessible' }) : Object.freeze({ valid: false, severity: 'error', code: 'img_missing_alt', detail: 'img element requires alt text or decorative flag' }),
  input: (attrs) => (String(attrs.label).trim().length > 0 || String(attrs.ariaLabel).trim().length > 0) ? Object.freeze({ valid: true, severity: 'none', code: 'ok', detail: 'input accessible' }) : Object.freeze({ valid: false, severity: 'error', code: 'input_unlabeled', detail: 'input element requires label or ariaLabel' }),
  button: (attrs) => (String(attrs.text).trim().length > 0 || String(attrs.ariaLabel).trim().length > 0) ? Object.freeze({ valid: true, severity: 'none', code: 'ok', detail: 'button accessible' }) : Object.freeze({ valid: false, severity: 'error', code: 'button_unnamed', detail: 'button element requires text or ariaLabel' }),
  a: (attrs) => String(attrs.href).trim().length > 0 ? _auditLinkName(String(attrs.text).trim().length > 0 || String(attrs.ariaLabel).trim().length > 0) : Object.freeze({ valid: false, severity: 'error', code: 'link_missing_href', detail: 'a element requires non-empty href' })
});

export function _no_match_tag(tag) {
  return Object.freeze({
    code: 'tag_invalid',
    message: `auditElementA11y: expected tag in [${Object.keys(AUDIT_RULES).join(', ')}], received ${String(tag)}`
  });
}

export function _auditLinkName(hasName) {
  return Boolean(hasName) ? Object.freeze({ valid: true, severity: 'none', code: 'ok', detail: 'a accessible' }) : Object.freeze({ valid: false, severity: 'error', code: 'link_unnamed', detail: 'a element requires text or ariaLabel' });
}

export function auditElementA11y(tag, attrs) {
  return Object.hasOwn(AUDIT_RULES, tag) ? AUDIT_RULES[tag](attrs) : _no_match_tag(tag);
}
