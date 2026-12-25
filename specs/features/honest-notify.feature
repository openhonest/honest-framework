Feature: honest-notify — product-level user notification policy composed above honest-alerts

  Pure preference projection, compliance suppression, quiet-hours deferral, digest batching,
  and external provider feedback normalization. Hands off deliverable notifications to
  honest-alerts without duplicating actor routing, delivery queues, or mailbox projections.

  Scenario: _no_match_channel
    Given an unsupported notification channel string
    When _no_match_channel is called
    Then it returns a Fault with code channel_invalid naming plan_user_notification, the expected channels dom/email/push/sms, and the received channel

  Scenario: _no_match_category
    Given an unsupported notification category string
    When _no_match_category is called
    Then it returns a Fault with code category_invalid naming plan_user_notification, the expected categories transactional/digest/marketing, and the received category

  Scenario: _no_match_cadence
    Given an unsupported digest cadence string
    When _no_match_cadence is called
    Then it returns a Fault with code cadence_invalid naming project_preferences, the expected cadences immediate/daily/weekly, and the received cadence

  Scenario: _no_match_signal
    Given an unsupported external provider feedback signal string
    When _no_match_signal is called
    Then it returns a Fault with code signal_invalid naming normalize_provider_feedback, the expected signals hard_bounce/soft_bounce/spam_complaint/unsubscribe, and the received signal

  Scenario: normalize_provider_feedback
    Given an inbound provider feedback dict with signal and channel
    When normalize_provider_feedback is called
    Then it maps closed signals hard_bounce, soft_bounce, spam_complaint, and unsubscribe to canonical preference events with suppress_address flags, or calls _no_match_signal on unknown signals

  Scenario: _apply_pref_event
    Given a current preference state dict or Fault and one preference event dict
    When _apply_pref_event is called
    Then it propagates an incoming Fault, validates closed event kinds and cadence values via _no_match_cadence, and returns a fresh updated preference dict without mutating the input state

  Scenario: project_preferences
    Given an ordered list of user preference events
    When project_preferences is called
    Then it folds every event over the default initial preferences via _apply_pref_event and returns the projected preference dict or the first Fault encountered

  Scenario: _check_suppression
    Given a category, a channel, and projected user preferences
    When _check_suppression is called
    Then it suppresses hard-bounced email even for transactional messages, suppresses non-transactional messages on global unsubscribe or muted channel/category, and otherwise returns suppressed false

  Scenario: resolve_delivery_timing
    Given a category, a local hour, and projected user preferences
    When resolve_delivery_timing is called
    Then it batches daily or weekly digests, defers non-transactional sends falling inside overnight or daytime quiet hours by exact delay_seconds, and otherwise sends immediately via honest-alerts

  Scenario: _build_notify_plan
    Given validated notification fields and projected user preferences
    When _build_notify_plan is called
    Then it combines _check_suppression and resolve_delivery_timing to return either a suppress decision or an action with an alerts_handoff record targeting honest-alerts

  Scenario: plan_user_notification
    Given a notification request dict and projected user preferences
    When plan_user_notification is called
    Then it validates non-empty user_id and template_key, checks channel and category against closed tables via _no_match_channel and _no_match_category, resolves locale and local_hour fallbacks, and delegates to _build_notify_plan

  Scenario: evaluate_notify_workflow
    Given a payload dict containing user preference events and a notification request
    When evaluate_notify_workflow is called
    Then it projects preferences via project_preferences, propagates any Fault via is_fault, and otherwise returns the plan produced by plan_user_notification
