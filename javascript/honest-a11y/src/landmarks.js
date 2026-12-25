const LANDMARK_ROLES = Object.freeze({
  main: "Main content",
  navigation: "Primary navigation",
  complementary: "Complementary",
  banner: "Site banner",
  contentinfo: "Content info",
  region: "Region",
  search: "Search",
});

export function _no_match_landmark(role) {
  return Object.freeze({
    code: "landmark_invalid",
    message: `patchLandmark: expected role in [${Object.keys(LANDMARK_ROLES).join(
      ", "
    )}], received ${String(role)}`,
  });
}

export function patchLandmark(role, label) {
  const cleanLabel = String(label).trim();
  const ariaLabel = cleanLabel.length > 0 ? cleanLabel : LANDMARK_ROLES[role];
  return Object.hasOwn(LANDMARK_ROLES, role)
    ? Object.freeze({ role: String(role), "aria-label": ariaLabel })
    : _no_match_landmark(role);
}

export function patchSkipLink(target, text) {
  const rawTarget = String(target).trim();
  const cleanText = String(text).trim();
  const linkText = cleanText.length > 0 ? cleanText : "Skip to main content";
  const validTarget = rawTarget.startsWith("#") && rawTarget.length > 1;
  return validTarget
    ? Object.freeze({ href: rawTarget, text: linkText, className: "ha-skip-link" })
    : Object.freeze({
        code: "skip_target_invalid",
        message: `patchSkipLink: expected target starting with '#', received ${rawTarget}`,
      });
}

export function patchSrOnly(text) {
  const cleanText = String(text).trim();
  return cleanText.length > 0
    ? Object.freeze({ text: cleanText, className: "ha-sr-only" })
    : Object.freeze({
        code: "sr_text_empty",
        message: "patchSrOnly: expected non-empty screen-reader text, received empty",
      });
}
