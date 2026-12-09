Feature: honest-mutation synthetic conformance

  # hd: python/honest-mutation/honest-mutation-conformance.hd::main
  Scenario: main refuses every argument
    Given argv: list<str> holding --live, then a probe name
    When main is called
    Then it answers 2 and no probe runs

  # hd: python/honest-mutation/honest-mutation-conformance.hd::run_inventory
  Scenario: run_inventory runs no probe when the inventory is faulty
    Given argv: list<str> empty and a folder with one probe file that synthetic.txt omits
    When run_inventory is called
    Then it prints the fault, starts no probe and answers 1

  # hd: python/honest-mutation/honest-mutation-conformance.hd::run_inventory
  Scenario: run_inventory never reaches a live probe
    Given a probe in conformance_live that would record that it ran
    When run_inventory is called
    Then no record exists

  # hd: python/honest-mutation/honest-mutation-conformance.hd::read_inventory
  Scenario: read_inventory answers the list and the files of its own folder
    Given synthetic.txt with two names, three probe files and a sibling conformance_live folder
    When read_inventory is called
    Then Inventory holds the two lines and the three files and nothing from the sibling

  # hd: python/honest-mutation/honest-mutation-conformance.hd::inventory_faults
  Scenario: inventory_faults names each kind of mismatch
    Given inventory: Inventory that is empty, repeats a line, lists a missing probe and omits a present one
    When inventory_faults is called for each
    Then each answers one fault naming it, and an equal list and files answers none

  # hd: python/honest-mutation/honest-mutation-conformance.hd::run_probe
  Scenario: run_probe refuses a PostgreSQL program launched through subprocess
    Given name: str of a probe that launches through subprocess a program called pg_ctl outside its temporary directory, directly, by PATH, from a nested interpreter and with the error caught, then one inside it
    When run_probe is called for each
    Then the outside launches end refused without the program running and the inside one ends passed

  # hd: python/honest-mutation/honest-mutation-conformance.hd::run_probe
  Scenario: run_probe proves which package ran
    Given name: str of a probe that executes honest_mutation from another folder
    When run_probe is called
    Then it ends foreign_import

  # hd: python/honest-mutation/honest-mutation-conformance.hd::judge
  Scenario: judge answers 0 only for a full pass
    Given faults: list<str> and results: list<ProbeResult> with a fault, with no result, with one refused and with all passed
    When judge is called for each
    Then it answers 1, 1, 1 and 0

  # hd: python/honest-mutation/honest-mutation-conformance.hd::print_result
  Scenario: print_result names every probe that did not pass
    Given faults: list<str> and results: list<ProbeResult> with one passed and one timed_out
    When print_result is called
    Then the timed_out name is printed and the counts follow

  # hd: python/honest-mutation/honest-mutation-conformance.hd::read_inventory
  Scenario: read_inventory of the checked-in folder lists no live probe
    Given the checked-in conformance folder
    When its list and files are compared with the six probes that need a real server
    Then none of the six is listed or present and the list equals the files
