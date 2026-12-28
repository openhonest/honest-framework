Feature: mutate-remote — generic env-driven staged mutation offload and tree-SHA verified receipt fast-path

  # ---- the doors and readers ----

  Scenario: run_cli forwards sorted staged target selectors to orchestrate_mutation
    Given sorted staged mutation target selectors
    When run_cli is called
    Then it delegates directly to orchestrate_mutation and returns RunOutcome or Fault

  Scenario: read_env_config reads all five HONEST_MUTATION_* environment variables without echoing secrets
    Given process environment variables for backend, endpoint URL, bearer token, worker count, and receipt ID
    When read_env_config is called
    Then it returns an EnvConfig mapping with trimmed values and never prints HONEST_MUTATION_TOKEN

  Scenario: read_git_state computes exact staged git write-tree SHA and origin-reachable staged diff
    Given a git worktree with staged changes
    When read_git_state is called
    Then it returns GitState with the 40-character git write-tree SHA, origin-reachable baseCommit, and staged binary diff

  Scenario: read_cached_receipt_id reads a previously verified run ID keyed by staged tree SHA
    Given a local receipt cache directory and a 40-character staged tree SHA
    When read_cached_receipt_id is called
    Then it returns the cached runId when present or an empty runId on cache miss or unreadable cache file

  # ---- the orchestrator ----

  Scenario: orchestrate_mutation routes local, remote_http, and remote_receipt through MUTATION_BACKENDS with zero silent fallbacks
    Given sorted staged target selectors and environment configuration
    When orchestrate_mutation is called
    Then it resolves the closed backend key, dispatches through MUTATION_BACKENDS, and never silently falls back on error

  # ---- the pure core ----

  Scenario: resolve_backend selects local when backend, URL, and receipt ID are unset
    Given EnvConfig with empty backendRaw, url, and receiptId
    When resolve_backend is called
    Then it returns ResolvedBackend with backend equal to local

  Scenario: resolve_backend selects remote_http when URL and token are set and backend is unset
    Given EnvConfig with url and token set and empty backendRaw and receiptId
    When resolve_backend is called
    Then it returns ResolvedBackend with backend equal to remote_http

  Scenario: resolve_backend selects remote_receipt when receiptId, URL, and token are set
    Given EnvConfig with url, token, and receiptId set
    When resolve_backend is called
    Then it returns ResolvedBackend with backend equal to remote_receipt

  Scenario: resolve_backend fails closed with verbose no_match Fault on unknown HONEST_MUTATION_BACKEND
    Given EnvConfig with an unknown HONEST_MUTATION_BACKEND value
    When resolve_backend is called
    Then it returns a verbose no_match Fault naming resolve_backend, expected backends local, remote_http, remote_receipt, and the received value

  Scenario: resolve_backend fails closed when HONEST_MUTATION_URL is set without HONEST_MUTATION_TOKEN
    Given EnvConfig with url set and empty token
    When resolve_backend is called
    Then it returns a Fault explaining that HONEST_MUTATION_TOKEN is required

  Scenario: verify_receipt_match passes when status completed, exit_code 0, gate_verdict passed, tree_sha matches, and targets are covered
    Given a completed remote receipt with exit_code 0, gate_verdict passed, matching 40-character tree_sha, and covering targets
    When verify_receipt_match is called
    Then it returns RunOutcome with exitCode 0 and a verified receipt summary message

  Scenario: verify_receipt_match fails closed on 1-byte staged tree_sha mismatch
    Given a completed remote receipt whose tree_sha differs from the local git write-tree SHA
    When verify_receipt_match is called
    Then it returns a Fault naming verify_receipt_match and both expected and received tree SHAs

  Scenario: verify_receipt_match fails closed when requested targets are not covered or gate_verdict is not passed
    Given a remote receipt missing a requested target or reporting a failed gate_verdict
    When verify_receipt_match is called
    Then it returns a Fault explaining the exact missing targets or non-passing verdict

  Scenario: build_run_payload builds exact POST /runs payload and fails closed on missing origin base or patch over 4 MiB
    Given a base_commit, sorted targets, worker count, and staged patch
    When build_run_payload is called
    Then it returns the validated payload dict or fails closed with a Fault when base_commit is unavailable or patch exceeds 4 MiB

  # ---- the writers ----

  Scenario: run_local executes local workspace uv run --all-packages python mutate.py
    Given a BackendContext resolved to local with staged target selectors
    When run_local is called
    Then it runs uv run --all-packages python mutate.py with those targets and returns RunOutcome or Fault

  Scenario: run_remote_http uses verified cached receipt fast-path or submits, polls, cancels on interrupt, verifies tree_sha, and caches receipt
    Given a BackendContext resolved to remote_http with staged git state and optional cached run ID
    When run_remote_http is called
    Then it returns immediately on a verified matching cached receipt or submits POST /runs, polls until terminal, cancels via DELETE on Ctrl+C, verifies tree_sha and passed verdict, and caches the verified run ID

  Scenario: verify_remote_receipt verifies an explicit HONEST_MUTATION_RECEIPT_ID fail-closed without falling through
    Given a BackendContext resolved to remote_receipt with an explicit receiptId
    When verify_remote_receipt is called
    Then it queries GET /runs/{receiptId} with Bearer auth and returns verified RunOutcome or fails closed with a verbose Fault on any mismatch
