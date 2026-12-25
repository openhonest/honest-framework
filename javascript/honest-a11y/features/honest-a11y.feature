Feature: honest-a11y — declarative WCAG 2.1 AA and ARIA accessibility projection

  One scenario per function point across src/*.js: pure ha-* attribute patches and WCAG 2.1 AA
  element audit validation over closed vocabularies with explicit verbose Fault values and zero
  silent fallbacks.

  Scenario: _no_match_landmark reports an unknown WCAG landmark role
    Given an unrecognized landmark role name
    When _no_match_landmark is called
    Then it returns a frozen landmark_invalid Fault naming patchLandmark, the closed roles, and the received role

  Scenario: patchLandmark projects a closed WCAG landmark role and accessible label
    Given a landmark role and an optional label
    When patchLandmark evaluates them
    Then it returns a frozen role and aria-label patch for valid roles, or a landmark_invalid Fault otherwise

  Scenario: patchSkipLink builds a skip-navigation link patch targeting an in-page fragment
    Given a target fragment selector and optional link text
    When patchSkipLink validates the target
    Then it returns a frozen ha-skip-link patch for non-empty hash targets, or a skip_target_invalid Fault otherwise

  Scenario: patchSrOnly builds a screen-reader-only text annotation patch
    Given screen-reader announcement text
    When patchSrOnly validates it
    Then it returns a frozen ha-sr-only patch for non-empty text, or an sr_text_empty Fault otherwise

  Scenario: _no_match_live_priority reports an unknown ARIA live priority
    Given an unrecognized live priority value
    When _no_match_live_priority is called
    Then it returns a frozen live_priority_invalid Fault naming patchLiveRegion, the closed priorities, and the received value

  Scenario: _no_match_live_mode reports an unknown ARIA live region mode
    Given an unrecognized live mode value
    When _no_match_live_mode is called
    Then it returns a frozen live_mode_invalid Fault naming patchLiveRegion, the closed modes, and the received value

  Scenario: _resolveLiveRegion pairs a validated live priority with a closed mode and atomic flag
    Given a valid live priority, a live mode, and an atomic flag
    When _resolveLiveRegion evaluates the mode
    Then it returns a frozen aria-live, aria-atomic, and role patch, or a live_mode_invalid Fault otherwise

  Scenario: patchLiveRegion projects ARIA live region attributes over closed priority and mode tables
    Given a live priority, a live mode, and an atomic flag
    When patchLiveRegion evaluates them
    Then it returns a frozen live-region patch for valid inputs, or a live_priority_invalid or live_mode_invalid Fault otherwise

  Scenario: _no_match_pressed reports an unknown button pressed state
    Given an unrecognized pressed state value
    When _no_match_pressed is called
    Then it returns a frozen pressed_invalid Fault naming patchButtonA11y, the closed states, and the received value

  Scenario: _buildInformativeImage validates alt text for a non-decorative image
    Given alt text and an optional describedBy reference
    When _buildInformativeImage checks the alt text
    Then it returns a frozen alt and aria-describedby patch when alt is non-empty, or a missing_alt Fault otherwise

  Scenario: patchImageA11y projects decorative or informative image accessibility attributes
    Given alt text, a decorative flag, and an optional describedBy reference
    When patchImageA11y evaluates them
    Then it returns a presentation patch for decorative images, or delegates informative images to _buildInformativeImage

  Scenario: patchButtonA11y projects toggle, busy, disabled, role, and tabindex button attributes
    Given a pressed state, a loading flag, and a nativeButton flag
    When patchButtonA11y evaluates them
    Then it returns a frozen button accessibility patch for valid pressed states, or a pressed_invalid Fault otherwise

  Scenario: patchFieldA11y projects form field ARIA attributes and character-count guidance
    Given required, invalid, describedBy, errorId, currentLen, and maxLen values
    When patchFieldA11y evaluates them
    Then it returns a frozen object with aria-required, aria-invalid, aria-describedby, aria-errormessage, and charCountText

  Scenario: _no_match_tag reports an unsupported WCAG audit element tag
    Given an unsupported element tag name
    When _no_match_tag is called
    Then it returns a frozen tag_invalid Fault naming auditElementA11y, the closed tags, and the received tag

  Scenario: _auditLinkName evaluates whether a link with href has an accessible name
    Given a boolean indicating whether link text or ariaLabel is present
    When _auditLinkName evaluates it
    Then it returns a frozen accessible audit verdict when named, or a link_unnamed error verdict otherwise

  Scenario: auditElementA11y audits img, input, button, and a elements against WCAG 2.1 AA rules
    Given an element tag and an attribute record
    When auditElementA11y evaluates the closed tag rules
    Then it returns a frozen audit verdict with valid, severity, code, and detail, or a tag_invalid Fault for unknown tags
