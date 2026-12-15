Feature: Python Utilities environment reads and schedule admission

  Scenario: read_environment_value reads one named environment value
    Given a requested environment variable
    When the reader runs
    Then it returns the raw value or nothing for an absent variable

  Scenario: _drive_schedule runs one schedule until its stop condition
    Given a schedule specification and a stop signal
    When the per-work loop runs
    Then it returns that schedule's report when it stops

  Scenario: run_single_schedule prepares the unnamed schedule
    Given the work, cadence, decision and stop signal
    When the single schedule operation runs
    Then it returns that work's report under the empty schedule key

  Scenario: run_schedule_group starts one loop for each supplied schedule
    Given named schedules and a shared stop signal
    When the schedule group runs
    Then it returns one report for each schedule in input order

  Scenario: execute_schedule forwards one spec and its stop signal
    Given a schedule specification and its stop signal
    When the schedule reader runs
    Then it returns the report from the per-work loop

  Scenario: await_schedule_group returns the completed loops in input order
    Given an ordered group of requested schedule operations
    When the event loop awaits the group
    Then it returns the results in the original order
