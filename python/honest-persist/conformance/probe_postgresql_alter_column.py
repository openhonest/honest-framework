# scenario: spell_operation applies a PostgreSQL column delta in place
# inherits: hd=python/honest-persist/honest-persist.hd::spell_operation -> feature=specs/features/honest-persist.feature::spell_operation applies a PostgreSQL column delta in place
"""Drive inert PostgreSQL spelling through the actual schema differ."""

from honest_persist import difference, is_fault, spell_operation


def _schema(declared_type, constraints):
    return {
        "tables": [{
            "name": 'ledger"rows',
            "columns": [{"name": 'net"amount', "declared_type": declared_type,
                         "renamed_from": None, "references": None}],
            "constraints": constraints,
            "indexes": [],
        }],
        "views": [],
    }


def _constraint(kind, value):
    return {"name": kind, "kind": kind, "value": value, "rule": None, "columns": ['net"amount']}


def probe_postgresql_alter_column():
    required = _constraint("not_null", None)
    default = _constraint("default", "O'Reilly")
    null_default = _constraint("default", None)
    prefix = 'ALTER TABLE "ledger""rows" ALTER COLUMN "net""amount" '
    cases = (
        (_schema("text", []), _schema("integer", []), prefix + 'TYPE integer USING "net""amount"::integer'),
        (_schema("text", []), _schema("text", [required]), prefix + "SET NOT NULL"),
        (_schema("text", [required]), _schema("text", []), prefix + "DROP NOT NULL"),
        (_schema("text", []), _schema("text", [default]), prefix + "SET DEFAULT 'O''Reilly'"),
        (_schema("text", [default]), _schema("text", [null_default]), prefix + "SET DEFAULT NULL"),
        (_schema("text", [default]), _schema("text", []), prefix + "DROP DEFAULT"),
        (_schema("text", []), _schema("text", [_constraint("unique", None)]), None),
    )
    cases += ((
        _schema("integer", [_constraint("default", 1)]),
        _schema("decimal", [required, _constraint("default", 2)]),
        prefix + 'DROP DEFAULT, ALTER COLUMN "net""amount" TYPE numeric USING "net""amount"::numeric, '
        'ALTER COLUMN "net""amount" SET NOT NULL, '
        'ALTER COLUMN "net""amount" SET DEFAULT 2',
    ),)
    failures = []
    for live, target, expected_text in cases:
        operation, = difference(live, target)
        for replicating in (False, True):
            result = spell_operation(operation, "postgresql", replicating)
            match expected_text:
                case None:
                    if not is_fault(result):
                        failures.append(f"unsupported constraint change produced SQL: {result!r}")
                case _:
                    expected = [{"text": expected_text, "parameters": {}}]
                    if result != expected:
                        failures.append(f"expected an in-place alteration {expected!r}, got {result!r}")
        legacy = {key: value for key, value in operation.items() if key != "changes"}
        result = spell_operation(legacy, "postgresql", False)
        if not is_fault(result) or result["code"] != "unsupported_column_alteration":
            failures.append(f"target-only alter did not return the declared fault: {result!r}")
        for engine in ("sqlite", "turso"):
            with_delta = spell_operation(operation, engine, False)
            without_delta = spell_operation(legacy, engine, False)
            copy = ('INSERT INTO "_honest_persist_tmp_ledger""rows" ("net""amount") '
                    'SELECT "net""amount" FROM "ledger""rows"')
            if with_delta != without_delta or {"text": copy, "parameters": {}} not in with_delta:
                failures.append(f"{engine} did not retain its reconstruction copy: {with_delta!r}")
    return failures
