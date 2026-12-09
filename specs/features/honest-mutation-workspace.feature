Feature: honest-mutation conformance workspace

  # hd: python/honest-mutation/honest-mutation-workspace.hd::make_workspace
  Scenario: make_workspace copies the pinned package source into a new owned workspace
    Given an empty temporary directory and the probe's files, then the same directory again, then a directory outside the temporary directory
    When make_workspace is called for each
    Then the copy has the bytes of the package under test and the digests match, and the other two are refused

  # hd: python/honest-mutation/honest-mutation-workspace.hd::run_in_workspace
  Scenario: run_in_workspace proves that the second interpreter imported the exact copy
    Given a workspace and a program that reports the file it imported
    When run_in_workspace is called
    Then the answer is the program's result and the reported file is in the copy

  # hd: python/honest-mutation/honest-mutation-workspace.hd::run_in_workspace
  Scenario: run_in_workspace refuses a wrong package selection
    Given a package of the same name in the working directory, a copy changed after it was pinned, a caller's PYTHONPATH, a module of the older layout, a program that imports nothing and one that imports a package from elsewhere
    When run_in_workspace is called for each
    Then it answers NOTHING with the reason for each

  # hd: python/honest-mutation/honest-mutation-workspace.hd::run_in_workspace
  Scenario: run_in_workspace leaks nothing from one case to the next
    Given two workspaces, the first of whose programs writes files, sets its environment, patches the harness and leaves a result
    When run_in_workspace is called for the second, and again for the first without a result
    Then the second sees none of it, and no earlier result answers a later call

  # hd: python/honest-mutation/honest-mutation-workspace.hd::run_in_workspace
  Scenario: run_in_workspace keeps a change the program makes in memory
    Given a program that replaces a function of the harness and a program that places a module in the module table
    When run_in_workspace is called for each
    Then each result shows the program's own change and the proof has no fault

  # hd: python/honest-mutation/honest-mutation-workspace.hd::proof_faults
  Scenario: proof_faults names every way an import can be wrong
    Given loaded: Loaded for the copy, then nothing, a module of the older layout, a file outside the copy, a file in a folder inside it and a changed digest
    When proof_faults is called for each
    Then it answers no fault for the first and a fault for each other

  # hd: python/honest-mutation/honest-mutation-workspace.hd::build_tree
  Scenario: build_tree hands its arguments to make_workspace and does nothing else
    Given root: str and files: dict<str, str>, then a make_workspace that answers and one that refuses
    When build_tree is called for each
    Then make_workspace receives root and files in order and unchanged, build_tree answers what it answered, and a refusal reaches the caller as it was raised

  # hd: python/honest-mutation/honest-mutation-workspace.hd::child
  Scenario: child hands its arguments to run_in_workspace and does nothing else
    Given root: str, script: str, payload: dict<str, str>, cwd: str, environment: dict<str, str> and timeout: int, then a run_in_workspace that answers and one that raises
    When child is called for each
    Then run_in_workspace receives the six arguments in order and unchanged, child answers what it answered, and a fault reaches the caller as it was raised

  # hd: python/honest-mutation/honest-mutation-workspace.hd::build_tree
  Scenario: build_tree is reached by its callers as a declared door
    Given every probe file of the conformance folder and the workspace declaration
    When the names the probes import from _workspace are read
    Then each is a boundary_in door that hands the call to one orchestrator no probe imports, and the declaration names each door in one import:_workspace entry and nothing else

  # hd: python/honest-mutation/honest-mutation-workspace.hd::child
  Scenario: child is reached by its callers as a declared door
    Given every probe file of the conformance folder and the workspace declaration
    When the names the probes import from _workspace are read
    Then child is one of them, is declared boundary_in, and its body is one return of run_in_workspace called with its own parameters in order
