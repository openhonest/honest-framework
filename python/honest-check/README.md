# honest-check

`honest-check` verifies the structural contracts and `.hd` conformance of Honest Code. When you point it at your source, it flags classes hiding state, `if`/`elif`/`else` dispatch on values, I/O outside declared boundaries, exceptions caught in business logic, and drift between code and `.hd` files. Alongside `honest-test` and the framework's live gates (exhaustive closed-domain tests, 100% branch coverage, and mutation adequacy), it keeps code aligned with Honest Code rules.

This README shows you how to install, run, and configure `honest-check`. For details on how rules work internally, read [`../CONTRIBUTING.md`](../CONTRIBUTING.md).

## Install

You install `honest-check` as a package in the framework's `uv` workspace. From the workspace root (`python/`), run:

```sh
uv sync
```

Syncing makes the `honest-check` command available through `uv run`.

## Run it

```sh
# Check a file or a directory (directories are searched recursively for .py)
uv run honest-check src/

# Check the current directory
uv run honest-check
```

`honest-check` returns CI-ready exit codes:

- `0` means no errors were found.
- `1` means `honest-check` found one or more errors and the build should fail.
- `2` means `honest-check` could not run because of bad config or unreadable source.

## Output formats

Select an output format with `--format`:

```sh
uv run honest-check src/ --format human    # default, for a terminal
uv run honest-check src/ --format json     # machine-readable
uv run honest-check src/ --format github   # GitHub Actions annotations
uv run honest-check src/ --format junit    # JUnit XML for CI test reports
```

Filter diagnostics by severity or rule ID:

```sh
uv run honest-check src/ --severity error      # hide warnings and info
uv run honest-check src/ --rule HC-P003        # run only this rule (repeatable)
uv run honest-check src/ --no-rule HC-P006     # suppress this rule (repeatable)
```

`--severity` changes only what `honest-check` prints; the exit code still fails whenever `honest-check` finds diagnostics at error severity.

## Configuration

Place a `honest-check.toml` file at your project root. `honest-check` searches your current directory and its ancestors, or you can pass `--config <path>` explicitly.

```toml
[check]
paths    = ["src/"]                              # what to check when no path is given
exclude  = ["**/migrations/**", "**/__pycache__/**"]   # glob patterns to skip
severity = "warning"                             # minimum severity to display

[rules]
disable  = ["HC-P006"]                           # rules to switch off project-wide
```

Flags you pass on the command line override settings from `honest-check.toml`.

## Suppressing a rule in source

When a line needs an explicit exception (such as a declared I/O boundary or a guard on primitive inputs), annotate it with a `# honest:` comment. Always write the directive in an actual comment, never inside a docstring.

```python
result = do_io()          # honest: ignore HC-P002      one line only

# honest: disable HC-P001                               start of a block
...
# honest: enable HC-P001                                end of the block

# honest: disable HC-P001, HC-P003                      several rules at once
```

If you write `disable` without a matching `enable`, `honest-check` keeps it active until the end of the file. Choose the narrowest scope possible so you keep every exception explicit and auditable.

## As a pre-commit gate

We wire `honest-check` into a pre-commit hook in this repository to block non-conformant code from landing. In your own project, run `honest-check` over staged sources and abort the commit on a non-zero exit code. Read `check-all.sh` and `check-affected.sh` in this repository for working examples.

## Editor integration (LSP)

`honest-check` speaks the Language Server Protocol over stdio so your editor can display inline diagnostics:

```sh
uv run honest-check --lsp
```

Configure your editor's LSP client to run that command for Python files.

## License

This package is licensed under Apache-2.0.
