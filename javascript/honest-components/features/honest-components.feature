Feature: honest-components — interactive component behaviours

  One scenario per function point: the named functions of the JavaScript reference implementation, each a
  pure enhancement over the DOM and honest-DOM's injected event bus (§2.4). Spec-captured from genX's uix
  (the reference of record). The shared enhancement runtime (applyChanges, enhance, scan) is the
  capability common to every component, kept as its own composed module; each component owns only its
  events and its pure handle. This increment carries the switch and the accordion, plus the CSS namespace
  contract (spec section 6): the pure transforms that scope an organism's styles and check its token API.

  Scenario: applyChanges writes an element's changed attributes
    Given an element and a change set
    When applyChanges writes it
    Then it sets each changed attribute, skips the prevent-default marker, and does nothing for an unchanged attribute or a null change set

  Scenario: enhance wires a component's behaviour through the injected event bus
    Given an element, an event bus, a component's events, and its handle
    When enhance subscribes it to those events
    Then firing an event applies the handled change and prevents the key default, and the returned unsubscribe tears down every subscription

  Scenario: scan enhances every unenhanced element matching a component's selector
    Given a root, an event bus, a selector, a component's events, and its handle
    When scan reads the elements matching the selector
    Then it enhances and marks unmarked matches with the scan root’s nearest component owner, including a matching root, and returns their unsubscribes

  Scenario: toggled reads a switch's next checked state from the DOM
    Given a switch element
    When toggled reads its aria-checked state
    Then it returns the negation of what the DOM currently shows, treating an absent value as not-checked

  Scenario: handle computes the attribute changes a switch event produces
    Given a switch element and a DOM event
    When handle reads them
    Then it returns the toggled aria-checked change for a click or an activation key, and nothing for another key

  Scenario: accordionExpanded reads an accordion header's next expanded state from the DOM
    Given an accordion header element
    When accordionExpanded reads its aria-expanded state
    Then it returns the negation of what the DOM currently shows, treating an absent value as collapsed

  Scenario: accordionHandle computes the attribute change an accordion event produces
    Given an accordion header element and a DOM event
    When accordionHandle reads them
    Then it returns the toggled aria-expanded change for a click or an activation key, and nothing for another key

  Scenario: splitRules splits CSS into its top-level rules, brace-aware
    Given CSS text with comments, strings, and a nested at-rule
    When splitRules walks it
    Then it returns each top-level rule's prelude and body verbatim, counting a brace only outside comments and strings

  Scenario: scopeCss scopes an organism's selectors under its BEM block
    Given an organism's CSS file and its block name
    When scopeCss rewrites it
    Then it scopes each selector alternative, preserving safe BEM anchors, bare global selectors and group at-rule preludes

  Scenario: tokenContractViolations checks the style.json to CSS token bijection
    Given an organism manifest with owned tokens and declared Page uses and its CSS
    When tokenContractViolations compares them
    Then every real var reference must match exactly one valid declaration
    And unused owned tokens, unused Page uses, duplicate uses, and foreign names are reported

  Scenario: mergeTokenContracts merges every component's tokens and fails loudly on a duplicate
    Given the style.json manifests of the installed components
    When mergeTokenContracts collects their tokens
    Then it returns one key-to-description contract, throwing and naming both owners when two components declare the same token

  Scenario: owns reserves Page token names even for a component named ht
    Given a component block and a CSS custom property name
    When owns checks the block prefix and the Page namespace
    Then only names in the component namespace outside the Page namespace are owned

  Scenario: decodeCssIdentifier decodes escapes before comparing CSS names
    Given an identifier with literal and hexadecimal CSS escapes
    When decodeCssIdentifier normalizes the spelling
    Then equivalent names match and an invalid code point becomes a replacement character

  Scenario: cssVarReferences extracts custom property references from CSS
    Given CSS with comments, quoted strings and nested functions
    When cssVarReferences reads the text
    Then it yields the exact names read by var functions, including fallbacks

  Scenario: selectorTokens preserves only the top-level tokens of a selector
    Given a selector with functions, attribute values and CSS escapes
    When selectorTokens reads it
    Then nested delimiters do not participate in namespace decisions

  Scenario: splitSelectors separates only top-level selector alternatives
    Given a selector list with top-level and nested commas
    When splitSelectors reads that list
    Then each top-level alternative remains whole

  Scenario: scopeSelector keeps only selectors anchored to their owned namespace or intentionally global
    Given a selector and block name
    When scopeSelector applies the namespace
    Then ownership is based on the exact BEM class and does not allow an initial sibling escape
