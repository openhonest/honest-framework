Feature: Interactions in server-rendered universal UI primitives

  Scenario: ownedControls respects nested component ownership
    Given controls matching the widget selector
    When a control has a different nearest component
    Then it is excluded from the widget's controls

  Scenario: eventControl finds the control that owns a click on its label
    Given a button containing a label and a nested component
    When the label or nested component receives an event
    Then the button handles only the label's event

  Scenario: navigationTarget wraps on the widget's axis
    Given an ordered list of controls
    When an arrow, Home or End is pressed on a control
    Then the destination wraps or jumps to the requested end

  Scenario: tabsHandle recognizes selection and navigation
    Given a tab group with button tabs
    When a tab receives a click or a horizontal navigation key
    Then the group requests selection and suppresses only the navigation key default

  Scenario: selectTab links selection to panel visibility
    Given tabs with aria-controls identifying server-rendered panels
    When one tab is selected
    Then only it receives focus, selection and a tab stop, and only its panel is shown

  Scenario: modalHandle coordinates native toggle and interactive modal events
    Given a modal dialog or modal container
    When a toggle, click, or Escape keydown event occurs
    Then aria-hidden, data-open, dialog methods, and focus stay synchronized

  Scenario: modalInteract handles modal trigger, close, backdrop, and Escape
    Given a modal container with trigger, panel, close button, and optional backdrop
    When the user opens, closes, clicks the backdrop, or presses Escape
    Then modalInteract dispatches open or close patches while ignoring unrelated events

  Scenario: modalOpenPatch opens a modal panel and focuses its close control
    Given a closed modal panel with opener and closer controls
    When modalOpenPatch builds the opening change set
    Then it calls showModal, marks panel and openers open, and focuses the close control or panel

  Scenario: modalClosePatch closes a modal panel and restores trigger focus
    Given an open modal panel with opener controls
    When modalClosePatch builds the closing change set
    Then it calls close, removes open, sets aria-hidden true, and restores focus to the trigger

  Scenario: drawerHandle coordinates drawer open, close, backdrop, and Escape
    Given a drawer container with trigger, dialog or panel, close button, and optional backdrop
    When the user opens, closes, clicks the backdrop, or presses Escape
    Then drawerHandle dispatches open or close patches and ignores unrelated events

  Scenario: drawerOpenPatch opens a drawer panel and focuses its close control
    Given a closed drawer panel with opener and closer controls
    When drawerOpenPatch builds the opening change set
    Then it calls showModal, marks panel and openers open, and focuses the close control or panel

  Scenario: drawerClosePatch closes a drawer panel and restores trigger focus
    Given an open drawer panel with opener controls
    When drawerClosePatch builds the closing change set
    Then it calls close, removes open, sets aria-hidden true, and restores focus to the trigger

  Scenario: dropdownHandle coordinates trigger toggle, selection, keyboard, and focusout
    Given a dropdown container with trigger and menu items
    When the trigger or an item is clicked, keys are pressed, or focus leaves
    Then dropdownHandle opens, navigates, selects, or closes the menu with aria-expanded synced

  Scenario: dropdownKey handles keyboard navigation, activation, and Escape in a dropdown
    Given a dropdown trigger and enabled menu items
    When ArrowUp, ArrowDown, Home, End, Enter, Space, or Escape is pressed
    Then dropdownKey opens on arrows, moves focus, selects active items, or closes to the trigger

  Scenario: dropdownStatePatch updates dropdown menu visibility and trigger expansion
    Given a dropdown menu and trigger controls
    When dropdownStatePatch builds an open or closed change set
    Then it synchronizes hidden, aria-hidden, data-open, aria-expanded, and focus

  Scenario: dropdownSelectPatch records a selected menu item and closes the dropdown
    Given an open dropdown menu and selected item
    When dropdownSelectPatch builds the selection change set
    Then it records data-selected, hides the menu, resets aria-expanded, and focuses the trigger

  Scenario: popoverHandle toggles, dismisses on Escape or outside interaction, and syncs toggle
    Given a popover container with trigger, panel, and optional close button
    When the trigger or closer is clicked, Escape is pressed, focus leaves, or toggle fires
    Then popoverHandle updates aria-expanded, aria-hidden, data-open, hidden, and focus

  Scenario: popoverPatch updates popover panel visibility and trigger expansion
    Given a popover panel and trigger controls
    When popoverPatch builds an open or closed change set
    Then it synchronizes hidden, aria-hidden, data-open, aria-expanded, and focus

  Scenario: pickerHandle coordinates single-select and multi-select listbox interactions
    Given a picker listbox with enabled and disabled options
    When an option is clicked or navigated and activated by keyboard
    Then pickerHandle skips disabled options, moves roving tabindex, and updates selection count

  Scenario: selectOption updates option selection state and selected count
    Given enabled picker options and a target option
    When selectOption computes the next selection in single or multi-select mode
    Then it updates aria-selected, roving tabindex, focus, and data-selected-count

  Scenario: focusOption moves roving tabindex and focus to a picker option
    Given enabled picker options and a navigation destination
    When focusOption builds the navigation change set
    Then only the destination gets tabindex 0 and focus with key default prevented

  Scenario: selectionBarHandle coordinates row toggles, select-all, and clear selection
    Given a selection bar with row checkboxes, select-all checkbox, toolbar, and clear button
    When a row or select-all changes or the clear button is clicked
    Then selectionBarHandle synchronizes checkboxes, indeterminate state, count, and visibility

  Scenario: selectionPatch builds synchronized selection bar attributes and properties
    Given row checkboxes, select-all controls, toolbars, counters, and selected count
    When selectionPatch builds the change set
    Then it sets data-selected-count, checked, indeterminate, aria-checked, textContent, and auto-hide

  Scenario: noticeBandHandle dismisses an owned notice on button click
    Given a notice band with notices, dismiss buttons, counters, and an empty-state indicator
    When a dismiss button or its child is clicked
    Then noticeBandHandle dismisses only the owning notice and ignores unrelated clicks

  Scenario: noticeDismissPatch hides a notice and updates remaining count and empty state
    Given active notices, a dismissed notice, empty indicators, and counters
    When noticeDismissPatch builds the dismissal change set
    Then it hides the notice with data-dismissed true, updates counts, shows empty state at zero, and focuses next

  Scenario: inlineTogglePressed reads an inline toggle's next pressed state from the DOM
    Given an inline toggle element
    When inlineTogglePressed reads its aria-pressed state
    Then it returns the negation of what the DOM currently shows, treating an absent value as not pressed

  Scenario: inlineToggleHandle toggles aria-pressed and data-state on click or activation key
    Given an inline toggle element and a DOM event
    When inlineToggleHandle reads them
    Then it toggles aria-pressed and data-state for click, Enter, or Space, and no-ops for other keys

  Scenario: tooltipHandle shows and hides a tooltip on hover, focus, and Escape
    Given a tooltip container with an owned tooltip panel
    When mouseenter, mouseleave, focusin, focusout, or Escape keydown occurs
    Then tooltipHandle synchronizes aria-hidden and data-open while ignoring unrelated events

  Scenario: tooltipPatch updates tooltip panel aria-hidden and data-open attributes
    Given a tooltip panel and target open state
    When tooltipPatch builds the change set
    Then it sets data-open on the root and aria-hidden and data-open on the panel
