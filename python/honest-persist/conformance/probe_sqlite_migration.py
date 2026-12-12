"""Public controls for SQLite schema planning, inspection and reconstruction."""

import asyncio
import json
import sqlite3

import honest_persist as hp


def column(name, declared_type, **facts):
    return {"name": name, "declared_type": declared_type, "renamed_from": None, "references": None, **facts}


def rule(name, kind, columns, value=None):
    return {"name": name, "kind": kind, "columns": columns, "value": value, "rule": None}


def table(name, columns, constraints=(), indexes=()):
    return {"name": name, "columns": columns, "constraints": list(constraints), "indexes": list(indexes)}


async def probe_sqlite_migration():
    cases = 0

    def expect(condition, message):
        nonlocal cases
        assert condition, message
        cases += 1

    empty = {"tables": [], "views": []}
    invalid = {"tables": [table("broken", [
        column("owner", "integer", references={"table": "gone", "column": "id", "on_delete": "refuse"}),
    ], [rule("pk", "primary_key", ["typo"])], [{"name": "ix", "columns": ["missing"], "unique": False}])],
        "views": [{"name": "v", "declaration": {"model": "gone", "across": [{"model": "another"}]}}]}
    fault = hp.validate_schema(invalid)
    expect(fault["code"] == "schema_invalid" and len(fault["detail"]["references"]) == 5, fault)
    expect(hp.diff(empty, invalid) == fault, "diff must propagate the schema fault")
    expect(hp.expand_schema(empty) is empty, "plain schema stays unchanged")
    bare = {"sample": {"columns": {"score": {"type": "integer", "check": "score >= 0"}}}}
    expect(hp.expand_schema(bare) is bare and hp.validate_schema(bare) is None, "bare schema is valid and unchanged")
    malformed = {"sample": {"columns": {"score": {"type": "integer", "check": "missing >= 0"}}}}
    expect(hp.validate_schema(malformed)["detail"]["references"] == [
        {"owner": "sample.check_score", "reference": "sample.missing"}
    ], "validate CHECK references before DDL")
    bare_plan = hp.diff({}, bare)
    expect(len(bare_plan["operations"]) == 1 and bare_plan["operations"][0]["table"] == "sample", bare_plan)
    expect(hp.requires_reconstruction({"kind": "alter_column"}, "sqlite") and
           not hp.requires_reconstruction({"kind": "create_table"}, "sqlite") and
           not hp.requires_reconstruction({"kind": "alter_column"}, "postgresql"), "reconstruction routing")
    predicate = hp.compile_check('"score" >= -2')
    expect(predicate({"score": -2}) and predicate({"score": None}) and not predicate({"score": -3}),
           "comparison boundary and SQL NULL")
    expect(hp.is_fault(hp.compile_check("score > 0); DROP TABLE x; --")), "refuse malformed CHECK")

    parent = table("parent", [column("id", "integer"), column("score", "integer"),
                              column("state", "text", literal_values=["new", "done", "new"])],
                   [rule("parent_pk", "primary_key", ["id"]), rule("score_check", "check", ["score"], "score >= 0"),
                    rule("state_default", "default", ["state"], "new")],
                   [{"name": "parent_score", "columns": ["score"], "unique": False}])
    child = table("child", [column("pid", "integer", references={
        "table": "parent", "column": "id", "on_delete": "cascade",
    })])
    target = {"tables": [child, parent], "views": []}
    expanded = hp.expand_schema(target)
    expect(expanded["tables"][0]["name"] == "_hp_enum_parent_state", "enum lookup table")
    expect(expanded["tables"][2]["columns"][2]["references"]["column"] == "value", "enum foreign key")
    plan = hp.diff(empty, target)
    expect(plan["execution_order"] == [0, 2, 1] and plan["dependencies"][1] == [2], plan)
    # JSON transport turns dependency-map indices into strings. Apply uses the ordered index list.
    plan = json.loads(json.dumps(plan))
    with sqlite3.connect(":memory:", isolation_level=None) as db:
        db.execute("PRAGMA foreign_keys = ON")
        result = await hp.apply(plan, target, db, "sqlite")
        expect(result["success"] and result["operations_applied"] == 3, result)
        live = await hp.schema_inspect(db, "sqlite", hp.how_to_inspect("sqlite"))
        same = hp.diff(live, target)
        expect(same == {"operations": [], "dependencies": {}, "execution_order": [], "ambiguities": []}, same)
        again = await hp.apply(same, target, db, "sqlite")
        expect(again.get("success") and db.execute("SELECT value FROM _hp_enum_parent_state ORDER BY value").fetchall()
               == [("done",), ("new",)], again)
        db.execute("INSERT INTO parent (id, score) VALUES (1, 2)")
        db.execute("INSERT INTO child VALUES (1)")
        for sql in ("INSERT INTO parent VALUES (2, -1, 'new')", "INSERT INTO parent VALUES (2, 1, 'bad')"):
            try:
                db.execute(sql)
            except sqlite3.IntegrityError:
                cases += 1
            else:
                raise AssertionError(f"SQLite accepted {sql}")

        keep = {**parent, "columns": [*parent["columns"][:2], {
            **parent["columns"][2], "literal_values": ["queued"],
        }]}
        changed_members = {"tables": [child, keep], "views": []}
        changed = await hp.apply(hp.diff(live, changed_members), changed_members, db, "sqlite")
        expect(changed.get("success") and db.execute("SELECT value FROM _hp_enum_parent_state ORDER BY value").fetchall()
               == [("new",), ("queued",)], "remove unused old members and preserve referenced members")
        expect(hp.is_fault(await hp.apply(hp.diff(empty, invalid), invalid, db, "sqlite")), "apply propagates validation")
        expect(hp.is_fault(await hp.apply({**same, "ambiguities": [{"message": "decision needed"}]}, target, db, "sqlite")),
               "apply refuses ambiguities before writes")

        stricter = {**parent, "constraints": [
            parent["constraints"][0], {**parent["constraints"][1], "value": "score >= 3"}, parent["constraints"][2],
        ]}
        strict_target = {"tables": [child, stricter], "views": []}
        refused = await hp.apply(hp.diff(live, strict_target), strict_target, db, "sqlite")
        expect(hp.is_fault(refused) and db.execute("SELECT score FROM parent").fetchall() == [(2,)],
               "CHECK failure rolls back reconstruction")
        expect(db.execute("PRAGMA foreign_keys").fetchone() == (1,), "enforcement restored after engine failure")
        permissive = {**parent, "constraints": [
            parent["constraints"][0], {**parent["constraints"][1], "value": "score >= 1"}, parent["constraints"][2],
        ]}
        all_target = {"tables": [child, permissive], "views": []}
        db.execute("CREATE TABLE _hp_tmp_parent_migration (leftover TEXT)")
        rebuilt = await hp.apply(hp.diff(live, all_target), all_target, db, "sqlite")
        expect(rebuilt["success"], rebuilt)
        expect(db.execute("PRAGMA index_info(parent_score)").fetchone()[2] == "score", "rebuild restores named index")
        live = await hp.schema_inspect(db, "sqlite", hp.how_to_inspect("sqlite"))
        expect(hp.diff(live, all_target) == same, "inspect rebuilt CHECK and foreign keys without churn")

        # Drop the checked column. The same parent rebuild must preserve the inbound cascade row.
        reduced = {**parent, "columns": [parent["columns"][0], parent["columns"][2]],
                   "constraints": [parent["constraints"][0], parent["constraints"][2]], "indexes": []}
        next_target = {"tables": [child, reduced], "views": []}
        result = await hp.apply(hp.diff(live, next_target), next_target, db, "sqlite")
        expect(result["success"] and db.execute("SELECT * FROM child").fetchall() == [(1,)], result)
        expect(db.execute("PRAGMA foreign_keys").fetchone() == (1,), "enforcement restored after commit")
        expect(db.execute("SELECT id, state FROM parent").fetchall() == [(1, "new")], "common columns copied")
        live = await hp.schema_inspect(db, "sqlite", hp.how_to_inspect("sqlite"))
        orphan = {**child, "columns": [column("pid", "integer", references={
            "table": "_hp_enum_parent_state", "column": "value", "on_delete": "refuse",
        })]}
        broken_target = {"tables": [orphan, reduced], "views": []}
        failed = await hp.apply(hp.diff(live, broken_target), broken_target, db, "sqlite")
        expect(hp.is_fault(failed) and failed["detail"]["violations"], failed)
        expect(db.execute("SELECT * FROM child").fetchall() == [(1,)], "invalid rebuild rolled back")
        expect(db.execute("PRAGMA foreign_keys").fetchone() == (1,), "enforcement restored after rollback")
        expect(not db.execute("SELECT name FROM sqlite_master WHERE name GLOB '_hp_tmp_*'").fetchall(),
               "no staging tables survive")
    writer = await hp.session_open_writer(":memory:", "sqlite")
    try:
        expect(writer.execute("PRAGMA foreign_keys").fetchone() == (1,), "normal SQLite writer enforces references")
    finally:
        writer.close()
    return cases


def run_sqlite_migration_law():
    asyncio.run(probe_sqlite_migration())
    return []


if __name__ == "__main__":
    print(f"SQLite migration public controls: {asyncio.run(probe_sqlite_migration())} passed")
