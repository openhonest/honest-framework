# honest-persist: Language-Agnostic Architecture Specification

**Version:** 0.1 (Draft) **Date:** March 2026 **Status:** Reverse-engineered from declaro-persistum Python implementation

---

## 1. Purpose

This document defines the exact algorithms, data structures, and conformance requirements that every implementation of honest-persist must satisfy.

An implementor reading this document should be able to build a conformant honest-persist in any language with async I/O support, without reading the Python source code.

### 1.1 What honest-persist Is

honest-persist is a **schema-first, pure-function persistence layer**. It replaces ORM session objects, identity maps, active record patterns, and migration revision chains with three ideas:

1. **Schema as data.** A schema is a plain data structure describing tables, columns, indexes, and constraints. No class hierarchy. No annotations    requiring a framework to parse. The schema is JSON-serializable.

2. **Migrations as a diff.** To migrate, you compare the schema you have against the schema you want. The diff is a pure function: same inputs,    same output. No revision chain. No linear history file. Branches carry    their own schema state without conflict.

3. **Queries as data.** A query is a plain data structure describing what SQL to run and with what parameters. Execution is a separate step. No    session. No unit of work. No identity map.

### 1.2 What honest-persist Is Not

honest-persist has no opinion about application architecture. It does not provide an active record base class, a repository pattern, or a unit of work. It provides the three things listed above and nothing else.

honest-persist does not own the database connection lifecycle. Connections are passed in. Pools are owned by the caller. honest-persist functions take a connection and return data.

### 1.3 honest-persist in the Honest Framework

```
honest-type       — classify tokens into typed manifests
honest-persist    — schema as data; migrations as diff; queries as data
honest-chain      — compose pure functions into pipelines
honest-observe    — event sourcing and observability
honest-check      — static verification across all layers
```

honest-persist sits at the I/O boundary. Its query execution functions are explicitly boundary functions — they perform I/O. Everything above the execution layer is pure.

---

## 2. Schema Loaders

A schema is a plain data structure. Any mechanism that produces that data structure is a valid schema source. honest-persist does not mandate how schemas are defined — only what they must contain.

### 2.1 The Idiomatic Loader Pattern

Implementations are expected to provide a **schema loader** that reads from the idiomatic type or model system of the host language and produces a `Schema` dict. This is not optional ceremony — it is how honest-persist integrates naturally into each language's existing ecosystem.

**Python:** The reference implementation reads from Pydantic `BaseModel` subclasses decorated with `@table(name)`. Field types, `Literal` annotations, and `Field(json_schema_extra=...)` metadata translate directly to `Column` definitions; an inner `Meta` class carries a composite primary key, indexes, and constraints. The loader is `load_schema_from_models(*models)`, a pure function taking the model classes. It is an **optional adapter** — Pydantic is never a dependency of the pure core; an adopter installs `honest-persist[pydantic]` and imports the loader from `honest_persist.loader`. A hand-written `Schema` dict needs none of it (section 2.2).

A second optional adapter, `load_schema_from_django(*models)` in `honest_persist.django_loader` (installed via `honest-persist[django]`), reads Django model definitions the same way: each model's `_meta` fields become `Column` definitions — field types mapped to abstract SQL types, `null` to nullability, `primary_key` and `unique` to flags, `choices` to `literal_values`, a `ForeignKey` to a `references`, and a value default to a SQL literal — keyed by Django's db column names. Both loaders render a host default value to its SQL literal through one shared, dependency-free helper, so a Django codebase and a Pydantic codebase reach the same `Schema` shape. Neither framework is imported by the pure core.

Other languages have equivalent idiomatic sources:

| Language   | Idiomatic Source                            |
|------------|---------------------------------------------|
| Python     | Pydantic models (`@table` decorator)        |
| TypeScript | Zod schemas or type-annotated class fields  |
| Go         | Struct tags (`db:`, `honest:`)              |
| Ruby       | ActiveModel-style class definitions         |
| Elixir     | Ecto schema definitions (read-only)         |
| Java       | Record classes with annotations             |

The loader is a pure function: it reads the type definitions and returns a `Schema` dict. No I/O. No database contact. The same schema definition produces the same `Schema` dict every time.

### 2.2 Plain Dict Schemas Are Always Valid

The idiomatic loader is a convenience. A `Schema` dict written by hand, or generated by any other means (TOML files, JSON config, code generation), is equally valid. The loader does not gate access to honest-persist.

This matters for:
- Languages without a dominant model library
- Tooling that generates schemas from existing databases (introspection)
- Tests that construct schemas programmatically

### 2.3 What the Loader Must Produce

Regardless of source, the output must conform to the `Schema` type in section 4.5. The loader is responsible for:

1. Mapping host-language types to SQL type strings (`str` → `"text"`, `int` → `"integer"`, `UUID` → `"uuid"`, etc.)
2. Extracting column constraints (`nullable`, `default`, `unique`, `primary_key`, `references`)
3. Converting `Literal` or equivalent enum types to `literal_values` lists
4. Passing through migration hints (`renamed_from`, `is_new`) if the source annotation system supports them

Type mapping is dialect-aware. The loader produces abstract type names (`"text"`, `"integer"`, `"uuid"`). The applier resolves these to dialect-specific SQL types at execution time.

---

## 3. Core Concepts

### 3.1 Schema

A schema is a flat dict mapping table names to table definitions:

```
Schema = dict[TableName, Table]
```

A schema is a complete description of the desired database state. It is not a migration script. It is not a diff. It is the destination. Two schemas can be compared with `diff()` to produce the operations that transform one into the other.

Views, triggers, and procedures are not tables; they live alongside the tables in a `SchemaDefinition` (section 4.15), which is the complete unit `diff()` and `apply()` operate on. A bare `Schema` (tables only) is the common case and is accepted as a tables-only definition.

### 3.2 Dialect

honest-persist is polymorphic across SQL dialects. The supported dialects are:

```
"postgresql"  — PostgreSQL via the host language's async driver
"sqlite"      — SQLite via the host language's driver (synchronous; wrapped for async, see 7.4)
"turso"       — Turso embedded with optional Cloud sync (MVCC, Rust-native)
```

Dialect is declared at pool creation time. All operations are dialect-aware. Application code does not contain dialect conditionals — dialect differences are resolved inside honest-persist, in lookup tables.

### 3.2.1 Choosing a Store

A store is chosen on properties that survive a release, never on a vendor's current build. A version's defect is a dated operational fact: it belongs in the notes an operator keeps, with the date it was measured, so a reader can check whether it still holds. A standard that names one is wrong on the day it is repaired.

Four questions decide it.

**Where does the engine run?** Embedded in the process, or reached over a network. Embedded removes a hop and a failure mode, and it makes the store's availability the process's own. Networked lets many processes share one truth.

**Where do migrations run?** Against the same place the application reads, or against a primary the application does not read directly. A store whose replication carries data but not schema needs its DDL applied at the primary, and the migration workflow differs accordingly (§5.2, §5.5).

**Does it offer a single-command atomic test-and-set?** One operation whose return value distinguishes "I took it" from "someone else holds it". This is the property Honest Code principle 19 requires of any guard, and it is what makes a store usable for coordination between instances. A store without one forces a read then a write, which is the check-then-act that principle forbids.

**What consistency does it claim?** Read the vendor's own statement of what a committed write guarantees, and against which concurrent readers and writers. Claims differ by journal mode and by configuration within a single engine, so the question is answered per configuration, not per product.

The three SQL dialects honest-persist drives (§3.2) answer them differently, and the differences are architectural rather than versioned.

**SQLite.** The engine is a library inside your process and the database is one file. There is no network hop, so there is no network failure mode, and the database's availability is the process's own. One writer at a time; readers run concurrently under WAL. Migrations run in-process against the file. Choose it when exactly one process writes and the data lives with the application: a single-node service, a desktop or embedded application, a test database, a local copy of something authoritative elsewhere. Stop choosing it the moment a second process must write, because the property that makes it simple is the one that then fails.

**Turso.** The same engine with a replica model. The application reads a local embedded copy at local-file latency and writes reach a remote primary through sync, so it buys SQLite's read latency against a shared source of truth. The cost is the sync seam, and it has two edges. A read can be behind the primary, so a read is not guaranteed to reflect another instance's last write. And schema changes have to reach the primary rather than the local replica, which is why migration takes a different path here (§5.2, §5.5). Choose it when reads dominate heavily, read latency matters, and the application tolerates a replica that is briefly behind. Do not choose it when a read must see the last write from somewhere else.

**PostgreSQL.** A server reached over a network, doing its own concurrency control. Many concurrent writers, transactional DDL, and the richest constraint and type system of the three, which matters because a constraint the database enforces is one the application cannot forget. The cost is the hop and an operational component you run and monitor. Choose it when more than one process writes, when a write must be immediately visible to every reader, or when you need a constraint the other two cannot express.

Two questions separate them, and they are worth asking in this order. **How many processes write?** One is SQLite; more than one is Turso or Postgres. **Must a read see the last write?** If yes, Postgres; if a brief lag is acceptable, Turso. Default to PostgreSQL when the answers are not yet known, because it is the choice whose failure modes are visible rather than silent, and moving off it later is cheaper than discovering you needed it.

The architectural shape above is durable. Anything finer — a journal mode, an isolation level, a sync guarantee — is read from the engine's own documentation for the version and configuration in hand, not from here.

**Redis is not one of them.** It is not SQL, it declares no schema, and honest-persist carries no Redis backend and will not gain one. Its defining property is the third question: single-command atomic operations. That makes it the natural answer for **operational state shared across horizontally scaled instances** — sessions, rate-limit counters, in-flight locks, presence — and that is the one job for which the framework sanctions it.

Three bounds apply to that use.

- **Losing the store logs somebody out; it does not lose a record.** If the business would notice the data missing, it is not operational state and it does not go here.
- **Every write is a single atomic command.** `SET NX`, `INCR`, `EXPIRE`. A read followed by a write across instances is the check-then-act principle 19 forbids, and it is the defect this permission would otherwise introduce. Redis is the single mutator honest-state requires only while the instances issue commands it serialises.
- **Each use is declared where it happens.** honest-check `HC-P006` warns on a `redis` import, and the sanctioned use does not exempt the rule. It carries `# honest: disable HC-P006 <reason>` at the site, so every Redis use in a tree is greppable with its justification attached and the boundary can be audited rather than assumed. `HC-SUP001` and `HC-SUP002` already reject a dead directive and one that carries no reason.

### 3.3 The Three Layers

honest-persist has three distinct layers. They compose but do not bleed into each other:

```
Schema Layer    — define_table(), diff(), apply()
                  Pure functions (diff) + I/O boundary (apply)

Query Layer     — table(), select(), insert(), update(), delete()
                  Pure functions (builders) + I/O boundary (execute)

Pool Layer      — internal to honest-persist. Never caller-facing.
                  Pools are created, cached, and closed by persist.
```

---

## 4. Data Structures

All data structures are plain dicts (TypedDict in Python, plain objects in JavaScript, structs in Go). No class instances. JSON-serializable.

### 4.1 Column

```
Column = {
    type:           String          -- SQL type: "text", "integer", "uuid", "timestamptz", etc.
    nullable:       Bool            -- default: true
    default:        String?         -- SQL expression as string, e.g. "gen_random_uuid()"
    primary_key:    Bool            -- default: false
    unique:         Bool            -- default: false
    references:     String?         -- FK target as "table.column"
    on_delete:      DeleteAction?   -- "cascade" | "set null" | "restrict" | "no action"
    on_update:      UpdateAction?   -- same values as on_delete
    check:          String?         -- CHECK constraint expression
    literal_values: [String]?       -- enum values from Literal type (auto-generates lookup table)
    renamed_from:   String?         -- migration hint: previous column name
    is_new:         Bool?           -- migration hint: explicitly new (suppresses ambiguity warning)
}
```

### 4.2 Index

```
Index = {
    columns:  [String]    -- column names in the index (required)
    unique:   Bool        -- default: false
    where:    String?     -- partial index condition
    using:    String?     -- index method: "btree", "hash", "gin", "gist", etc.
}
```

### 4.3 Constraint

```
Constraint = {
    type:       "check" | "unique" | "exclude"
    expression: String?   -- for CHECK constraints
    columns:    [String]? -- for UNIQUE constraints
}
```

### 4.4 Table

```
Table = {
    columns:      dict[String, Column]       -- required
    primary_key:  [String]?                  -- composite PK (if not in column)
    indexes:      dict[String, Index]?
    constraints:  dict[String, Constraint]?
    renamed_from: String?                    -- migration hint: previous table name
}
```

### 4.5 Schema

```
Schema = dict[String, Table]   -- table name → Table
```

### 4.6 Operation

A single DDL operation. The `op` field is the discriminator. The `details` field carries op-specific data.

```
Operation = {
    op: OperationType
    table: String
    details: dict[String, Any]
}

OperationType =
    "create_table"    | "drop_table"      | "rename_table"
    "add_column"      | "drop_column"     | "rename_column"  | "alter_column"
    "add_index"       | "drop_index"
    "add_constraint"  | "drop_constraint"
    "add_foreign_key" | "drop_foreign_key"
    "create_view"     | "drop_view"       | "alter_view"
    "create_trigger"  | "drop_trigger"
    "create_function" | "drop_function"   | "replace_function"
```

The view, trigger, and function operations diff the schema objects in sections 4.12-4.14; their generation rules are in section 5.7.

### 4.7 DiffResult

```
DiffResult = {
    operations:      [Operation]
    dependencies:    dict[Int, [Int]]    -- op index → [dep op indices]
    execution_order: [Int]               -- topologically sorted op indices
    ambiguities:     [Ambiguity]         -- unresolved changes requiring human decision
}
```

### 4.8 Ambiguity

```
Ambiguity = {
    type:        "possible_rename" | "confirm_drop" | "type_change"
    table:       String
    from_column: String?
    to_column:   String?
    column:      String?
    confidence:  Float       -- 0.0 to 1.0
    message:     String      -- human-readable description
}
```

### 4.9 ApplyResult

```
ApplyResult = {
    success:             Bool
    executed_sql:        [String]
    operations_applied:  Int
    error:               String?
    error_operation:     Int?
}
```

### 4.10 Query

```
Query = {
    sql:     String
    params:  dict[String, Any]
    op:      "select" | "insert" | "update" | "delete" | "raw"
}
```

A Query is a plain data structure. It has no execute method. Execution is always a separate function call at the I/O boundary.

### 4.11 LatencyRecord

```
LatencyRecord = {
    ts:          String    -- ISO timestamp
    tier:        String    -- caller-supplied label
    op:          String    -- "select" | "insert" | "update" | "delete"
    duration_ms: Float
    success:     Bool
    sql:         String
    error:       String?
}
```

### 4.12 View

A view is a named query. A materialized view is a view whose result is stored and refreshed; on dialects without native materialized views it is emulated by a registry entry, a backing table, and refresh triggers (section 6.6).

```
View = {
    query:        String           -- the SELECT defining the view
    materialized: Bool             -- default: false
    refresh:      RefreshStrategy? -- materialized only: "manual" | "trigger" | "on_commit"
    depends_on:   [String]?        -- tables/views this view reads (dependency ordering)
}
```

### 4.13 Trigger

```
Trigger = {
    table:  String                          -- the table the trigger fires on
    timing: "before" | "after" | "instead_of"
    events: [String]                        -- "insert" | "update" | "delete"
    body:   String                          -- trigger body (dialect SQL)
    when:   String?                         -- optional condition
}
```

### 4.14 Procedure

A stored procedure or function. Functions are replaceable (`CREATE OR REPLACE`); procedures without replace semantics are dropped and recreated.

```
Procedure = {
    kind:     "function" | "procedure"
    params:   [Parameter]   -- ordered parameters
    returns:  String?       -- return type (functions)
    body:     String        -- the body (dialect SQL)
    language: String?       -- e.g. "sql", "plpgsql"
}

Parameter = {
    name: String
    type: String
    mode: "in" | "out" | "inout"   -- default: "in"
}
```

The `query` and `body` fields carry dialect SQL: the spec is language-agnostic about the *structure* of these objects and how they *diff*, while the SQL inside them is dialect- specific (section 12).

### 4.15 SchemaDefinition

`Schema` (section 4.5) is the tables. The complete declared state a migration targets — the tables plus the extended objects of sections 4.12-4.14 — is a SchemaDefinition:

```
SchemaDefinition = {
    tables:     Schema                  -- dict[String, Table]   (required)
    views:      dict[String, View]?
    triggers:   dict[String, Trigger]?
    procedures: dict[String, Procedure]?
}
```

`diff()`, `apply()`, and `validate_schema()` operate on a SchemaDefinition: the table set- theory (section 5.1) runs over its `tables`, the extended-object diff (section 5.7) over its `views`/`triggers`/`procedures`, and schema validation (section 5.6) over both.

As a convenience, a bare `Schema` — a `dict[String, Table]` with no extended objects — is accepted anywhere a SchemaDefinition is expected and is read as `{ tables: <that> }`. So a tables-only definition needs no wrapper, every tables-only example in this spec remains valid, and an implementation may support tables only until it adds extended objects.

---

## 5. Schema Layer

### 5.1 diff() — Pure Function

```
diff(current: SchemaDefinition, target: SchemaDefinition, decisions?: dict) → DiffResult
```

Computes the operations needed to transform `current` into `target`. This is a pure function: no I/O, no side effects, same inputs produce same output. `current` and `target` are SchemaDefinitions (section 4.15); a bare `dict[String, Table]` is accepted as a tables-only definition. The algorithm below operates on the `tables`; the extended objects (views, triggers, procedures) diff on the same pass (section 5.7).

**Algorithm:**

```
FUNCTION diff(current, target, decisions):
    decisions = decisions or {}
    operations = []

    // Set theory on table names
    current_tables = set(current.keys())
    target_tables  = set(target.keys())

    dropped_tables  = current_tables - target_tables
    added_tables    = target_tables - current_tables
    modified_tables = current_tables ∩ target_tables

    // Resolve renames (check renamed_from hints before treating as drop+add)
    actual_drops = {}
    actual_adds  = {}
    renames      = []

    FOR EACH added_table IN added_tables:
        renamed_from = target[added_table].get("renamed_from")
        IF renamed_from AND renamed_from IN dropped_tables:
            renames.append((renamed_from, added_table))
        ELSE:
            actual_adds.add(added_table)

    FOR EACH dropped_table IN dropped_tables:
        IF NOT any(r[0] == dropped_table for r in renames):
            actual_drops.add(dropped_table)

    // Generate operations (in this order)
    FOR EACH table IN actual_drops:
        operations.append({ op: "drop_table", table: table, details: {} })

    FOR EACH (from, to) IN renames:
        operations.append({ op: "rename_table", table: from, details: { new_name: to } })

    FOR EACH table IN actual_adds:
        operations.append({ op: "create_table", table: table, details: target[table] })

    FOR EACH table IN modified_tables:
        operations.extend(diff_table(table, current[table], target[table]))

    // Ambiguity detection (see section 5.3)
    ambiguities = detect_ambiguities(current, target, decisions)

    // Dependency ordering (see section 5.4)
    dependencies    = build_dependency_graph(operations)
    execution_order = topological_sort(operations, dependencies)

    RETURN {
        operations:      operations,
        dependencies:    dependencies,
        execution_order: execution_order,
        ambiguities:     ambiguities,
    }
```

**Column diff follows the same set theory:**

```
FUNCTION diff_columns(table_name, current_table, target_table):
    current_cols = current_table.get("columns", {})
    target_cols  = target_table.get("columns", {})

    dropped = set(current_cols.keys()) - set(target_cols.keys())
    added   = set(target_cols.keys())  - set(current_cols.keys())
    common  = set(current_cols.keys()) ∩ set(target_cols.keys())

    // Same rename detection as tables (renamed_from hint)
    // ... resolve actual_drops, actual_adds, renames ...

    FOR EACH col IN actual_drops:   emit drop_column
    FOR EACH (from, to) IN renames: emit rename_column
    FOR EACH col IN actual_adds:    emit add_column

    FOR EACH col IN common:
        changes = compute_column_alterations(current_cols[col], target_cols[col])
        IF changes:
            emit alter_column with changes

    // FK diff (drop old, add new, or drop+add if changed)
    fk_ops = diff_foreign_keys(table_name, current_cols, target_cols)
    operations.extend(fk_ops)
```

**Column alteration detection:**

```
FUNCTION compute_column_alterations(current_col, target_col):
    changes = {}

    IF current_col.type != target_col.type:
        changes["type"] = { from: current_col.type, to: target_col.type }

    current_nullable = current_col.get("nullable", true)
    target_nullable  = target_col.get("nullable", true)
    IF current_nullable != target_nullable:
        changes["nullable"] = { from: current_nullable, to: target_nullable }

    IF current_col.get("default") != target_col.get("default"):
        changes["default"] = { from: current_col.default, to: target_col.default }

    RETURN changes IF changes ELSE null
```

### 5.2 apply() — I/O Boundary

```
apply(result: DiffResult, target: SchemaDefinition, conn: Connection, dialect: Dialect) → ApplyResult
```

Executes the operations from a DiffResult against the database. This is an I/O boundary function — async, like execute and transactions (section 7.4, 7.5), awaiting the connection's `execute` and its sync-push pause/resume. It is not pure.

Operations execute in `execution_order` (topologically sorted). On any failure, execution halts. The ApplyResult records what was executed before failure. An operation that cannot be applied in place on the dialect is routed through table reconstruction (section 5.5) rather than a single DDL statement. `apply()` takes the target SchemaDefinition because reconstructing a table requires its full target column definitions, which the operation deltas alone do not carry.

**DDL on a Turso embedded replica.** Turso's WAL sync replicates DML but not DDL, so DDL cannot reach the cloud by pushing it through the replica's sync connection — the sync engine would try to replay schema changes against tables the cloud does not yet have. On a cloud-synced Turso database, `apply()` uses a **migrate-remote flow**: open a clean replica, pull the current cloud state, apply the DDL locally, and push the result — so the schema change reaches the cloud without the sync engine attempting to replicate DDL.

**The migrate-remote interface.** `apply()` detects a cloud-synced connection by a truthy `synced` attribute on the connection, duck-typed the same way it probes for `pause_push`. On a cloud-synced connection it wraps the operations: it awaits `conn.pull()` to bring the replica to the current cloud state before applying any operation, applies the operations locally, and, only when every operation succeeded, awaits `conn.push()` to send the completed schema to the cloud. A failed migration is never pushed, so the cloud never sees a partial schema. A connection with no `synced` attribute, or a falsy one, applies directly, exactly as before. Opening the clean replica is the caller's responsibility; `pull()` is what brings it to the current cloud state.

**Rule: apply() refuses to run if DiffResult.ambiguities is non-empty.** Ambiguities must be resolved before applying. This is enforced, not advisory.

### 5.3 Ambiguity Detection

An ambiguity is a change that honest-persist cannot resolve safely without human input. Two conditions produce ambiguities:

**Possible rename:** A column was dropped in current and a new column appeared in target, with no `renamed_from` hint. If both columns have the same type, this might be a rename — or it might be a genuine drop and add.

```
confidence = 1.0   IF types match AND names are similar (edit distance ≤ 2)
           = 0.7   IF types match
           = 0.0   IF types differ
```

Ambiguities with confidence < 0.5 are not reported — they are treated as genuine drop+add.

**Resolution:** Ambiguities are resolved by adding `renamed_from` hints to the schema definition, or by supplying a decisions dict to `diff()`. The decisions dict maps `"table.column"` to a decision record.

### 5.4 Dependency Graph

Some operations must precede others. The dependency graph captures these relationships. Topological sort produces a valid execution order.

**Dependency rules (lookup table, not imperative logic):**

```
dependency_rules = {
    "add_foreign_key":   depends_on ["create_table"],   // referenced table must exist
    "add_column":        depends_on ["create_table"],   // table must exist
    "add_index":         depends_on ["create_table", "add_column"],
    "add_constraint":    depends_on ["create_table", "add_column"],
    "drop_foreign_key":  must_precede ["drop_table", "drop_column"],
    "drop_index":        must_precede ["drop_table", "drop_column"],
    "drop_constraint":   must_precede ["drop_table", "drop_column"],
    "drop_column":       must_precede ["drop_table"],
}
```

If the dependency graph contains a cycle, `diff()` returns a fault. A cycle is a design error in the schema (mutual FK references require a workaround such as deferred constraints).

### 5.5 Table Reconstruction

Not every operation can be expressed as a single DDL statement on every dialect. PostgreSQL alters columns and constraints in place; SQLite and Turso cannot change a column's type, drop its NOT NULL, or add/drop a foreign key in place. For those (operation, dialect) pairs, `apply()` must rebuild the table rather than issue one statement — otherwise the operation either errors or, worse, silently no-ops and `apply()` reports success while the schema drifts from its definition.

PostgreSQL spells the supported column delta with `ALTER COLUMN` actions on the existing column. A type change casts the existing value, a nullability change sets or drops `NOT NULL`, and a default change sets or drops the default without rewriting existing rows. When a type change replaces an existing default, PostgreSQL drops the old default before converting the column and sets the replacement afterward. A legacy operation that carries only the target definition or an operation that includes an unsupported constraint change returns a fault before producing SQL. The existing SQLite and Turso reconstruction consumes the full target definition.

**`requires_reconstruction(op, dialect)`** is a pure lookup returning true when an operation cannot be applied in place on a dialect. For SQLite and Turso it is `{ alter_column, add_foreign_key, drop_foreign_key, drop_constraint }`; for PostgreSQL it is empty.

**The reconstruction strategy** is a single transaction. It is language-agnostic; the exact SQL is dialect-specific (section 12):

```
FUNCTION reconstruct_table(table, target_definition, conn, dialect):
    WITHIN one transaction, with foreign-key checks disabled:
        1. create a temporary table with the target column definitions
        2. INSERT INTO temp SELECT <columns common to old and new> FROM table
        3. drop the original table
        4. rename the temporary table to the original name
        5. recreate the table's indexes
        6. re-enable foreign-key checks and verify every foreign key still points at a real row
```

`apply()` routes each operation to reconstruction or direct DDL by consulting `requires_reconstruction`. Reconstruction is atomic: a failure at any step rolls the whole transaction back, so a table is never left half-migrated. A temporary table left by a crashed reconstruction follows a naming convention (`_hp_tmp_{table}_{id}`) and is recovered on the next run.

This makes the `apply()` contract — *after `apply()`, the database matches the target schema* — hold on every dialect, not just the ones with in-place alteration.

**Turso cloud-synced databases.** A Turso embedded replica's sync loop replicates only DML, and it must never observe a reconstruction's intermediate state (a table dropped but not yet renamed). `apply()` therefore **pauses sync push for the duration of the reconstruction transaction** and resumes it afterward, so the cloud sees the completed table, never a half-migrated one.

### 5.6 Schema Validation

A schema is validated for internal consistency before it is diffed or applied. This is a construction-time check, not a runtime surprise — the same discipline `vocabulary()` and `state_machine()` follow.

**`validate_schema(schema)` checks:**

- every foreign-key `references` (`"table.column"`) targets a table and column that exist in the schema,
- every composite `primary_key`, index, and constraint names only columns that exist on its table,
- every view's `depends_on` names objects that exist.

A schema that fails validation returns a fault (`schema_invalid`) listing each broken reference. A schema with a dangling foreign key cannot be diffed or applied — the error surfaces at the schema, where it can be read, not at the database, where it cannot.

### 5.7 Extended-Object Diff

Views, triggers, and procedures (sections 4.12-4.14) are carried in the SchemaDefinition's `views`/`triggers`/`procedures` maps (section 4.15) and diff by the same set theory as tables: present-in-target-only is created, present-in-current-only is dropped, present-in-both-but- changed is replaced.

- **Views.** A changed `query` emits `drop_view` + `create_view` (or `alter_view` where the dialect supports replacing a view). A view's `depends_on` participates in the dependency   graph (section 5.4): a view is created after the tables and views it reads and dropped   before them. A materialized view instead emits its backing table, registry row, and refresh   triggers (section 6.6).
- **Triggers.** A changed trigger emits `drop_trigger` + `create_trigger`, ordered after the table it fires on.
- **Functions** are replaceable: a change emits `replace_function` (`CREATE OR REPLACE`), so dependents are not invalidated. **Procedures** without replace semantics emit   `drop_function` + `create_function`.

Because `query` and `body` are opaque dialect SQL, the diff compares them as strings: any difference is a change. Semantic equivalence across whitespace or dialect rewriting is not attempted — a normalized definition in, a normalized definition out.

---

## 6. Abstractions

honest-persist compiles high-level type declarations into relational structures that behave identically across dialects. The application declares intent — an enum, a hierarchy, an array, a range; honest-persist generates the tables, constraints, and operations that realize it. Every abstraction reduces to ordinary tables and queries, so nothing in the abstraction layer escapes the verification the rest of the library is subject to.

The abstraction expansion is a single pure function, `expand_schema(schema) -> schema`. It rewrites every abstraction declaration in a schema into the ordinary tables, columns, and constraints that realize it, and runs before the schema is diffed or applied. Nothing downstream sees an abstraction: diff, apply, and inspect operate only on the relational expansion, which is therefore subject to exactly the same verification as any hand-written schema. A schema that declares no abstraction is returned unchanged in shape.

### 6.1 Enums

`Literal` type annotations on columns generate lookup tables with foreign key constraints. This is the honest-persist mechanism for enforcing enum values across all dialects, consistently.

**Given:**

```python
status: Literal["pending", "confirmed", "shipped"]
```

**honest-persist generates:**

```sql
-- Lookup table (name convention: _hp_enum_{table}_{column})
CREATE TABLE _hp_enum_orders_status (value TEXT PRIMARY KEY);
INSERT INTO _hp_enum_orders_status VALUES ('pending'), ('confirmed'), ('shipped');

-- Column with FK
ALTER TABLE orders ADD COLUMN status TEXT NOT NULL DEFAULT 'pending'
    REFERENCES _hp_enum_orders_status(value);
```

**Migration behavior:**

Adding a value: `INSERT INTO _hp_enum_orders_status VALUES ('cancelled')`. Removing a value: `DELETE FROM _hp_enum_orders_status WHERE value = 'cancelled'` — fails if existing rows reference it (FK enforcement). This is correct: you cannot safely remove an enum value that data depends on.

This mechanism is dialect-agnostic. SQLite, PostgreSQL, and Turso all support FK constraints. The lookup table approach works identically across all three.

A column carries its enum membership as `literal_values`. The pure `expand_schema` transform (section 6) rewrites it: the column becomes a text column referencing `_hp_enum_{table}_{column}` (keeping its nullability and default), and the lookup table is generated carrying the allowed values as seed rows. After applying the schema, the migration workflow runs `enum_seed_queries(schema, dialect)` — one idempotent insert-or-ignore per seed row, in the dialect's ignore form (`INSERT OR IGNORE` on SQLite and Turso, `ON CONFLICT DO NOTHING` on PostgreSQL) — so the lookup holds exactly the declared values and re-running the migration adds new ones without disturbing existing rows. Removing a value is a `DELETE` from the lookup, which the foreign key refuses while any row still references it.

### 6.2 CHECK Constraint Enforcement

A `check` declared on a column, or a CHECK `constraint`, must be **enforced** on every dialect — not merely declared. An engine that silently ignores a CHECK leaves the schema lying about what it guarantees: the constraint says the data is constrained; the database does not enforce it. A declared-but-unenforced constraint is exactly the dishonesty the framework refuses.

Where the dialect enforces CHECK natively, honest-persist emits it as DDL. Where it does not (older engines, some Turso configurations), honest-persist **compiles the CHECK expression into a row validator** and enforces it at the write boundary:

```
FUNCTION compile_check(expression) -> RowValidator:
    parse the CHECK expression into an expression tree
    return a pure function (row -> Bool) that evaluates the tree against a row
```

The expression is parsed once (a pure function) into honest-persist's own closed, finite CHECK-expression vocabulary, so honest-test enumerates it and verifies each operator compiles on every dialect (section 11). A declared CHECK that can be neither natively enforced nor compiled is a construction-time fault — never a silently dropped guarantee.

### 6.3 Hierarchy

A column declared as a hierarchy — `{ "type": "hierarchy" }`, a self-referential parent reference — compiles to a **closure table** alongside the base table. The column becomes a nullable parent reference of the base table's primary-key type (a root has no parent), and a generated `_hp_closure_{table}` stores every ancestor/descendant pair with its depth: `ancestor`, `descendant` (both the node-id type), and `depth` (integer). The closure turns subtree, ancestor, and descendant queries into a single indexed read instead of a recursive walk, on every dialect.

The maintenance and query logic are pure query builders over the closure (section 7): `closure_insert(table, node, parent)` adds a node — its self-pair at depth 0 plus a pair from every ancestor of the parent; `closure_descendants(table, node)` and `closure_ancestors(table, node)` read a subtree or an ancestor chain in one query; `closure_delete(table, node)` removes a node and its whole subtree; and `closure_move(table, node, new_parent)` relocates a subtree as two steps — detach its cross-links to the old ancestors, then reconnect it under the new parent's ancestors. The application sees a hierarchy declaration; the relational expansion is honest-persist's.

### 6.4 Arrays and Maps

A column declared as an array — `{ "type": "array", "element_type": "<type>" }` — or a map — `{ "type": "map", "key_type": "<type>", "value_type": "<type>" }` — compiles to a **junction table**, one row per element, keyed back to the owning row. The column is removed from the base table and a generated table takes its place:

- Array: `_hp_array_{table}_{column}` with `owner_id` (the owning row's key), `ordinal` (integer position), and `value` (the element type).
- Map: `_hp_map_{table}_{column}` with `owner_id`, `key` (the key type), and `value` (the value type).

The `owner_id` takes the base table's primary-key type, falling back to integer (the implicit rowid) when no primary key is declared. This keeps the data in first normal form and queryable on every dialect, rather than relying on a dialect-specific array or JSON type.

The element operations are pure query builders over the junction table, composing the ordinary query layer (section 7): `array_append`, `array_set`, `array_remove`, and `array_reindex` for arrays; `map_put` and `map_remove` for maps. `array_reindex` closes the gap a removal leaves, decrementing the ordinals above the removed position. Dialects with native array or JSON support may specialize the generation, but the declared structure and its operations are identical across dialects.

### 6.5 Ranges

A column declared as a range — `{ "type": "range", "bound_type": "<type>" }` — compiles to a **pair of bound columns**, `{column}_lower` and `{column}_upper` (each of `bound_type`, inheriting the declared column's nullability), and a CHECK constraint named `{column}_range` enforcing `{column}_lower <= {column}_upper`. This gives range semantics on dialects without a native range type, and reduces to the native type where one exists. The CHECK is rendered inline in the table's `CREATE TABLE`, so the bound invariant is enforced from the moment the table exists.

The expansion is part of the pure `expand_schema` transform (section 6): the application declares the range; honest-persist rewrites it to the two bound columns and the CHECK before the schema is diffed or applied. Overlap, containment, and adjacency are pure query terms over the bound columns — `range_overlaps(column, lower, upper)`, `range_contains(column, point)`, and `range_adjacent(column, lower, upper)` each return a parameterized WHERE condition (`{ "sql": ..., "params": ... }`). Two ranges overlap when each starts at or before the other ends; a range contains a point when the point lies between its bounds; two ranges are adjacent when one's upper bound equals the other's lower.

### 6.6 Materialized Views

A view with `materialized: true` (section 4.12) stores its result instead of recomputing it on every read. **honest-persist uses the database's native materialized view where the dialect has one, and backfills an equivalent where it does not.** PostgreSQL has a native `MATERIALIZED VIEW`; SQLite and Turso have nothing, so honest-persist reconstructs the same behaviour from ordinary relational objects. Either way a materialized view is subject to the same verification as any hand-written object, and — this is the invariant that matters — a materialized view declared once produces the same observable result on every dialect: a stored, refreshable copy of the query.

The choice is `apply`'s, not the diff's. The diff is dialect-agnostic (section 5.1): it emits a single `create_matview` (or `drop_matview`) operation carrying the whole view definition. `apply`, which knows the dialect, renders that one operation into the dialect's statements. Nothing about the SQLite backing-table shape leaks into the PostgreSQL path or vice versa.

**The registry.** A materialized view is an extended object, so its canonical definition — the `query`, the `materialized` flag, the `refresh` strategy, and `depends_on` — is recorded in the `_hp_object` registry alongside every other view, trigger, and procedure (section 9.1). The definition round-trips through the registry identically on every dialect; only the stored form in the database differs.

**PostgreSQL (native).** `apply` renders:

```sql
CREATE MATERIALIZED VIEW {name} AS {query}
```

Refresh is the native `REFRESH MATERIALIZED VIEW {name}`. PostgreSQL does not auto-refresh a materialized view, so an auto-refresh strategy adds a trigger *function* that calls `REFRESH` and a statement-level trigger on each source table — the correct PostgreSQL mechanism, not an inline trigger body.

**SQLite / Turso (backfilled).** With no native materialized view, `apply` stores the result in a table of the same name:

```sql
CREATE TABLE {name} AS {query}
```

The database derives the backing table's columns from the query result, so honest-persist never parses the `query` — the `CREATE TABLE AS` form hands that to the database, exactly as it hands the opaque `query` and `body` strings everywhere else (section 5.7). Refresh clears and re-evaluates the query in place (`DELETE FROM {name}; INSERT INTO {name} {query}`) so the table and its indexes survive. An auto-refresh strategy adds an `AFTER` trigger on each source whose inline body runs that same refresh — SQLite's trigger form, which has no separate function.

`refresh_materialized_view(schema, name, dialect)` is the pure builder of the refresh statements for the dialect: the native `REFRESH` on PostgreSQL, the delete-and-reinsert on SQLite and Turso.

**Refresh strategy.** The `refresh` value selects when a refresh runs, on every dialect:

- **`manual`** — no triggers. The view refreshes only when the application calls for it. Correct when the result may lag its sources and a scheduled or on-demand refresh is enough.
- **`trigger`** — an `AFTER INSERT`, `AFTER UPDATE`, and `AFTER DELETE` trigger on every source table in `depends_on` (named `_hp_refresh_{name}_on_{source}_{event}`) re-runs the refresh, so any change   to a source keeps the view current. The trigger is rendered in the dialect's form — a function plus   statement-level triggers on PostgreSQL, an inline-body trigger on SQLite and Turso.
- **`on_commit`** — the same refresh triggers as `trigger`. Neither SQLite, Turso, nor a plain PostgreSQL trigger offers a deferred commit-time hook, so `on_commit` behaves as `trigger`; the   distinction is preserved in the registry and honored where a dialect offers a real commit hook.

**Diff and apply.** A materialized view is diffed as a view (section 5.7): creating one emits a single `create_matview` operation ordered after the sources it reads, dropping one emits `drop_matview`, and a change to `query`, `refresh`, or `depends_on` is a drop followed by a create. `apply` expands the operation into the dialect's statements — the native materialized view or the backing table, plus any refresh triggers — and its `_hp_object` row is kept in step by `object_registry_queries` after apply, like every other extended object (section 9.1).

**Round-trip.** The inspector reconstructs each `_hp_object` row of a materialized view into a `materialized` view in the schema's `views` map. On SQLite it treats the view's backing table and `_hp_refresh_*` triggers as owned rather than free-standing; on PostgreSQL the native materialized view is not a base table and never appears among the tables at all. Either way a schema whose materialized views already exist diffs to no operations.

---

## 7. Query Layer

### 7.1 Principle

A query is data. Building a query is a pure function. Executing a query is I/O. These are always separate steps.

```
// Pure — build the query
q = select(table="users", columns=["id", "email"], where={"status": "active"})

// I/O boundary — execute it
rows = await execute(q, conn)
```

No method chaining that hides execution. No `session.query(User).filter(...)`. The query object is always inspectable, loggable, and serializable before it runs.

### 7.2 Query Builders (Pure Functions)

All query builders return a `Query` dict. None perform I/O.

```
select(table, columns?, where?, order_by?, limit?, offset?, joins?) → Query
insert(table, values)                                               → Query
update(table, values, where)                                        → Query
delete(table, where)                                                → Query
raw(sql, params?)                                                   → Query
```

Each builder produces parameterized SQL. Parameters are always named, never positional. The `params` dict in the Query is the complete parameter set — no escaping needed at the caller site.

### 7.3 Schema-Checked Building

A query builder takes only names, and a misspelled or undeclared column — `emial` for `email` — is a typo that, with a raw builder, reaches the database as a runtime error in production. When the application's schema is available, honest-persist catches it earlier, at build time, with a pure check. This is validation against the *declared schema*, not the live database: it needs no connection and runs as a pure function, so honest-test enumerates it.

The schema-checked builders take the Schema as their first argument and return a Result — `ok(Query)` when every table and column the query names is declared, or a fault that lists exactly what was not found:

```
checked_select(schema, table, columns?, where?, order_by?, joins?, limit?, offset?) → Result
checked_insert(schema, table, values)                                              → Result
checked_update(schema, table, values, where)                                       → Result
checked_delete(schema, table, where)                                               → Result

Result =
    ok(Query)
  | err({code: "unknown_table",  detail: {table}})
  | err({code: "unknown_column", detail: {table, columns, declared}})
```

Every column the query names is checked: the selected columns, the WHERE keys, the ORDER BY keys, and the INSERT/UPDATE value keys. The `*` wildcard and an ORDER BY `-` prefix are recognised and skipped. A join's named table is checked for existence; its `ON` expression is raw SQL and is not column-checked, the same boundary `raw()` draws. `select` with no columns (all columns) and `raw()` carry no column names to check and so have no checked variant. On success the Result wraps exactly the Query the matching raw builder (section 7.2) produces, so the checked and raw layers never diverge.

There is **no proxy object, no attribute access, no method chaining**: the check is a pure function from `(schema, names)` to a Result, the same shape every other honest-persist validator returns. The bug it makes structurally catchable is an undeclared column reaching the database.

### 7.4 Execute (I/O Boundary)

```
execute(query: Query, conn: Connection)          → [Row]
execute_one(query: Query, conn: Connection)      → Row?
execute_scalar(query: Query, conn: Connection)   → Any?
execute_many(query: Query, conn: Connection)     → Int  // rows affected
```

All execute functions are async, and so is the connection they await — the spec's standing assumption is a host language with async I/O support (see the introduction). **Async is the layer's interface everywhere; synchrony lives only at the SQLite edge.** A backend with a native async driver is awaited directly. SQLite is the one inherently synchronous backend — an embedded library reached by a blocking in-process call, not a network service — so its driver is synchronous in every language. A SQLite connection adapter makes that one blocking call without stalling other work (for example, on a worker thread) and presents the async `execute` the boundary expects. Above that adapter, nothing is synchronous.

They accept a connection, not a pool. The connection is resolved and supplied by persist itself, from the manifest, by the routing described in section 8.1 — the application never acquires, holds, or closes one. `execute` is an internal boundary function whose collaborator happens to be a connection; it is not the surface an application calls with a connection it went and got. They return plain data: lists of dicts, single dicts, or scalars. `execute_one` and `execute_scalar` return nothing (the host language's null) when there are no rows.

The connection is the boundary's one collaborator, duck-typed: `await conn.execute(sql, params)` returns `{rows: [row, ...], rowcount: Int}`, where each row is a plain dict. `execute` returns `rows`; `execute_one` the first row or null; `execute_scalar` the first column of the first row or null; `execute_many` the `rowcount`. These functions do not catch — a driver error propagates to the outer boundary (honest-type's `catch_at_boundary`), the single place a fault is turned back into output.

**No ORM magic:** rows are returned as plain dicts (or language-equivalent plain data structures). No model instances. No lazy loading. No identity map. What comes back from the database is what you get.

### 7.5 Transactions

A transaction groups several writes into one all-or-nothing step: either every write commits, or none does. It is the sanctioned way to perform a multi-write operation, so a half-applied change is never left behind for another reader to see. Like execute (section 7.4) it is async, and its connection is the same duck-typed collaborator with three more awaited methods — `begin()`, `commit()`, `rollback()`.

**Signature:**

```
transaction(writes: [Query], conn: Connection) -> Result

Result =
    ok({results: [Integer]})                              -- each write's rows-affected count, in order
  | err({code: "write_failed", detail: {failed_at: Integer, message: String}})
```

Each write is an ordinary `insert`/`update`/`delete` Query (section 7.2): data, built by a pure function, inspectable before it runs.

**Semantics:**

1. All writes run inside a single database transaction (`begin` … `commit`).
2. If any write fails — a foreign-key, unique, or CHECK violation is the usual cause — the transaction rolls back and `err` is returned with `failed_at` set to the failing write's index and `message` carrying the driver's text. The code is `write_failed` because the boundary cannot, in general, tell one driver failure from another; an implementation whose driver raises a classifiable error MAY narrow it (for example to `constraint_violation`).
3. On success, all writes commit together. Another reader sees all of the changes or none of them.

**Execution algorithm:**

```
FUNCTION transaction(writes, conn):                      -- async; awaits the connection
    await conn.begin()
    results ← []
    FOR i, write IN enumerate(writes):
        TRY:
            results.append(await execute_many(write, conn))   -- section 7.4: rows affected
        CATCH any driver error as e:
            await conn.rollback()
            RETURN err({code: "write_failed", detail: {failed_at: i, message: text(e)}})
    await conn.commit()
    RETURN ok({results: results})
```

Catching here is sanctioned, exactly as in `apply` (section 5.2): a transaction cannot roll back without seeing the failure, so this one boundary function turns a driver error into control flow. Everywhere else, faults flow as data.

**Preconditions are ordinary code.** Where a write should happen only under some condition — a balance stays non-negative, a set keeps at least one required member — the developer writes that check as an ordinary early-return guard in the link before the write, the same as any other business rule, and honest-test reaches it through the pure-function strategy (honest-test section 5). The framework provides no special check-and-write primitive, and choosing an isolation level is the application's concern. Absorbing an engine's conflict aborts is not: see section 7.7.

### 7.6 Multiple Query Style APIs

honest-persist provides three query style APIs over the same Query/execute foundation. All three compile to the same Query dict. All three execute via the same execute functions.

**Native fluent:**
```python
results = await (
    users.select(users.id, users.email)
         .where(users.status == "active")
         .execute()
)
```

**Django-style:**
```python
results = await users.objects.filter(status="active").all()
```

**Prisma-style:**
```python
results = await users.prisma.find_many(where={"status": "active"})
```

The multiple styles are a concession to team familiarity. They do not change the underlying model: query is data, execution is I/O, no session, no state.

### 7.7 Conflict Retry at the Boundary

Some engines defer write-conflict detection to the commit. The write runs, and only then is the commit rejected, because another transaction touched the same data first. The engine's own sanctioned handling of that rejection is to roll it back and run it again.

A rejection of this kind is not a logical failure. The write was well formed and permitted. It lost a race. Nothing about the application's data or intent was wrong, and re-running the identical statement is expected to succeed.

**The boundary absorbs it, and the caller never learns it happened.** This follows from section 10. Which writes collide, and whether the engine detects collisions per row or per storage page, are engine properties. An application that handles conflict aborts must model the engine's detection granularity — and detection granularity changes between engines, and between versions of one engine. Push that upward and every caller has to change when the engine does.

**The retry is thin, and thin is a requirement, not a description.** It re-runs the identical unit, unchanged. It makes exactly one decision: is this rejection a conflict, or a logical failure? A conflict is retried. A constraint violation is never retried — it will fail identically however many times it runs, and it belongs to the caller, who wrote a value the schema forbids.

Thin is defined by what it excludes. No reordering of writes. No partial replay of a multi-write unit; the unit is the retry granularity, whole. No policy knob at this layer. A knob here would be the engine detail escaping into the caller by a different door, which is the thing section 10 forbids.

**The retryable set is declared per dialect, as data.** Each dialect declares which rejections mean contention. Classification is a lookup against that declaration, never a chain of conditionals over driver message text scattered through the boundary.

**The retry is bounded, and the bound is declared, not defaulted.** It sits beside the retryable set in the dialect's declaration, never as a literal inside the retry loop. The bound is load-bearing: under heavy contention it is the bound, not the engine, that decides how many writes land, so a value nobody chose is a value nobody can defend. This is not a contradiction of the no-knob rule above — the application does not set it, because the application does not know the engine. It is set once, deliberately, where the engine is known.

A bound is only meaningful next to the contention it was chosen for, so the declaration records that too: the level of concurrent contention at which this bound was verified to land every write. Without it the number is a preference. With it, it is a claim an operator can check against the traffic actually arriving, and a claim that can be shown false.

**Exhaustion is typed as contention, and it is an ordinary outcome.** When the bound is reached, the fault names contention as the cause. It is never reported as a constraint violation or a generic write failure. Reporting a lost race as the caller's error is a lie about whose fault it is, and it sends whoever debugs it to the wrong place. Contention exhaustion is not an exceptional condition to be handled at the last resort: on a contended row it is a routine result, and every consumer surface must carry it as one of the answers a write can give.

**The retry emits, and the first attempt is counted separately.** A retry nobody can see hides a real cost. The conflict rate is a joint property of the application's access pattern and the engine's detection granularity; an application whose writes contend badly is an application with a fixable design, and it cannot be fixed if the rate is invisible. Absorbing the failure is correct. Concealing the frequency is not.

The reason the first attempt is counted apart from the rest is that it degrades first. As contention rises, the share of writes that succeed without any retry falls steadily while the share that eventually land stays at everything — the retry quietly absorbs more and more, and nothing fails. By the time writes begin to fail outright, the system has already been running deep into its retry budget for some time. First-attempt success is therefore the leading indicator and the eventual success rate is the lagging one, and an implementation that emits only the second gives an operator no warning at all.

This is not the write queue's retry (section 8.6). That one governs how many times, and over how long, the system will try to make a write durable, which is a question the caller has a genuine stake in and answers itself. This one absorbs an artefact of the engine, which the caller has no stake in and cannot answer.

The bug category this eliminates: application code that must tell a lost race apart from its own error. Left to the caller, the two arrive by the same channel and are routinely conflated — a retryable contention abort gets reported to a user as invalid input, or a genuine constraint violation gets retried until a bound expires. Neither is recoverable once the distinction is lost, and only the layer that knows the engine can still make it.

---

## 8. Pool Layer

### 8.1 Internal Ownership

The caller never receives, manages, or closes a pool object. Pools are an internal concern of honest-persist. The caller sends a manifest. Persist resolves the correct pool internally and routes the operation.

The caller surface for database routing is manifest keys:

```
manifest = {
    db_id:      "users_db"      -- selects a registered database
    tenant_id:  "acme"          -- selects a per-tenant database (Turso cloud)
    credential: "read_replica"  -- selects a credential variant
    ...query data...
}
```

On receiving a manifest with a `db_id` or `tenant_id` it has not seen before, persist creates the pool, caches it, and serves the request. No caller action required.

### 8.1.1 Why this is worth pausing on: a pool with no hidden state

A connection pool is the textbook case of hidden, shared, mutable state. The usual version is a long-lived object that everything reaches into: it keeps a private cache of open connections, its methods quietly change that cache, and no caller can see what is inside or in what order things happened. That is precisely the shape the Honest Framework forbids: no Big State, no hidden mutation, no object whose methods rewrite their own innards. So an honest connection pool looks, at first, impossible.

It is not, and the way out is instructive. The pool is split into three plain pieces:

- **The routing is a pure function.** Deciding which pool a manifest wants is data in, data out (section 8.1). No state is touched and no I/O is performed.
- **The cache is an ordinary value, passed in and handed back.** It is not a field on an object or a module-level global. It is a plain map the caller   passes in and receives back, updated, next to the result. The state is visible   and explicit at every step, never lurking out of sight.
- **The only real I/O is a single injected function.** Opening a connection is the one impure act, and the framework never performs it: the adopter supplies a   `connect` function for their driver. The framework imports no database driver   at all.

Two things follow, and they are the point.

First, there is nothing hidden to corrupt. This is the bug category the design eliminates, and it is the worst one a pool can have: two requests stepping on a shared cache, a connection handed out twice, behaviour that depends on invisible history. When the cache is a value you hold and pass forward, there is no shared, hidden thing for one code path to mutate behind another's back. The state is yours, named, on every line.

Second, it is testable against a real database with no mocks. Because the one I/O seam is the injected `connect`, you can hand in a real driver, even a small in-memory database such as SQLite, and drive the whole pool and the query path above it against a genuine database: create a table, insert a row, read it back, and check the actual value returned. There are no mock connections to write and no fakes to drift from how the real thing behaves.

The lesson reaches past pools. Anything that seems to require a stateful, I/O-heavy object, a pool or a cache or a session store, can be built the same way: a pure decision in the middle, the state threaded through as a value, and the I/O pushed to one injected seam at the edge. The pool is just the sharpest example, because it is the component everyone expects to be impossible to do honestly.

### 8.2 Pool Lifecycle Variants

A manifest key named `db_lifecycle` controls how persist treats the database on first contact and at startup:

```
db_lifecycle values:
    "persistent"   -- default. Connect and reuse. Never recreate.
    "ephemeral"    -- recreate schema at server startup. Data does not survive restart.
    "on_demand"    -- create on first manifest, destroy when idle for threshold_ms.
```

`"ephemeral"` databases are recreated at startup in the order they appear in the persist configuration. This is the mechanism for test databases, scratch spaces, and session-scoped storage.

### 8.3 Fault Table

Every pool-layer failure is a typed fault, not an exception. The caller inspects the fault code and knows exactly what failed and who is responsible.

```
"unknown_database"      -- db_id in manifest not registered and no DSN provided
"unresolvable_dsn"      -- DSN provided but connection could not be established
"unknown_tenant"        -- tenant_id has no database and no resolver configured
"pool_exhausted"        -- all connections in use, request timed out
"pool_closed"           -- persist instance was shut down
"credential_rejected"   -- database refused the provided credential
"lifecycle_failed"      -- ephemeral recreation failed at startup
```

`"unknown_database"` and `"unknown_tenant"` are caller errors. `"pool_exhausted"` and `"lifecycle_failed"` are capacity or configuration errors. `"credential_rejected"` is a configuration error. The category field in the fault struct carries this distinction — the boundary maps it to the appropriate HTTP status or log level.

### 8.4 Security: The Vocabulary Is the Whitelist

`db_id`, `tenant_id`, and `credential` must be declared as bounded Set recognizers in the application vocabulary. A manifest cannot carry an arbitrary database identifier unless that identifier is a recognized member of the declared Set.

This is enforced structurally: honest-check rule HC-P013 warns when `db_id`, `tenant_id`, or `credential` appear in a manifest binding backed by an unbounded predicate recognizer. See section 11 (Conformance Requirements) and the honest-check specification for HC-P013.

### 8.5 Instrumentation via honest-observe

honest-persist emits directly to honest-observe from inside `execute()`. No middleware is involved. No sink callback. No caller wiring. `execute()` is already an I/O boundary function; emitting an event from it is the same pattern as any other boundary function calling `emit()`.

This is the correct architecture. The middleware instruments what happens before and after the chain. honest-persist instruments what happens inside the chain at the I/O boundary. Both feed the same event log.

**`hf.persist.query`** — emitted by `execute()` after every query

```
event_type:     "hf.persist.query"
aggregate_type: "persist"
aggregate_id:   db_id + ":" + table_name
payload: {
    db_id:          String,
    table_name:     String,
    operation:      "select" | "insert" | "update" | "delete" | "raw",
    row_count:      Integer,
    duration_ns:    Integer,
    sql_hash:       String,    -- SHA-256 of sql string; full sql only in development
    sql:            String?,   -- full sql in development mode only
    request_id:     String?,   -- from manifest context, joins to canonical event
    fault_code:     String?,   -- present if query failed
}
```

`sql_hash` is always present. `sql` is only included when `environment = "development"` — full SQL in production logs is a security concern. The hash is sufficient for grouping and identifying slow queries without exposing parameter values.

**Emit algorithm inside execute():**

```
FUNCTION execute(query, conn):
    start ← now_ns()

    TRY:
        result ← run_query(query, conn)
        duration ← now_ns() - start

        emit_internal("hf.persist.query", {
            db_id:       conn.db_id,
            table_name:  extract_table(query.sql),
            operation:   query.op,
            row_count:   len(result),
            duration_ns: duration,
            sql_hash:    sha256(query.sql),
            sql:         query.sql IF development_mode ELSE null,
            request_id:  current_request_id(),
            fault_code:  null,
        })

        RETURN result

    CATCH exception:
        duration ← now_ns() - start

        emit_internal("hf.persist.query", {
            db_id:       conn.db_id,
            table_name:  extract_table(query.sql),
            operation:   query.op,
            row_count:   0,
            duration_ns: duration,
            sql_hash:    sha256(query.sql),
            sql:         query.sql IF development_mode ELSE null,
            request_id:  current_request_id(),
            fault_code:  classify_exception(exception),
        })

        RAISE exception
```

`emit_internal()` writes directly to the honest-observe event log. It never blocks the query result. A failure in `emit_internal()` is logged to stderr and swallowed — it must never cause a query to fail.

`current_request_id()` reads the request ID from a context variable set by the honest-py intake middleware at the start of each request. This is the join key that allows `@catch_at_boundary` to sum `query_count` and `query_duration_ns` across all queries in a single request when assembling the `hf.request.canonical` event.

**Zero overhead when disabled.** When `observe_queries = false` in config, `emit_internal()` is a no-op. The check is a single boolean test before any work is done.

### 8.6 The Write Queue Is the Asynchronous Path

The application makes exactly one choice at this boundary: how it wants to wait. Nothing else crosses the line — no connection, no pool, no dialect, no engine setting (section 10).

**Synchronous** blocks, performs the write, and returns a success code. When it returns, the answer is known.

**Asynchronous** returns a ticket at once. Not a completed write, and not a connection — a claim the application redeems later, by collecting the ticket, or never. It trades certainty now for the caller's time back.

These are two different things, not two spellings of one thing. An asynchronous call that resolves only when the write is durable is a synchronous call with extra syntax.

The write queue is the mechanism of the asynchronous path, and only of it. It holds the write as data — its statement and its parameters — so the write survives being deferred, can be drained later, and can be re-run. The ticket is how the application composes its own atomicity: deposit three writes and collect all three to make them a unit; collect one before depositing the write that depends on it to express an ordering; collect only the one whose answer is needed and leave the rest running. Failure is per ticket, so one write can be retried while the others stand. No single fixed transaction shape fits every multi-write operation, and this does not impose one.

Each writer has a drainer that runs successive turns until the crew stops. An idle turn or a completed write leaves the drainer available for later deposits. A failed write settles its own ticket and does not end the worker. A turn that reports an unknown driver stops that drainer and reports which engine did not match.

**Under the synchronous path there is no queue.** The call waits, so there is nothing to defer. An application that chooses synchronous and still needs queuing — to smooth a burst, to batch, to bound its own concurrency — builds that queue in its own I/O layer, where it belongs, because it is that application's policy and not the database library's.

This is not a gap. A hidden queue beneath a synchronous call would return before the write was durable, which is precisely what synchronous promises it does not do. Providing one would make the return value a lie. The bug category the split eliminates: a call whose return value does not mean what its shape says it means.

```
write_queue config:
    threshold_ms:  Float    -- writes slower than this go to the queue
    path:          String   -- JSONL persistence (survives restarts)
    retry:         Bool     -- supervisor retries with exponential backoff
```

**Read transparency:** SELECT results merge pending queue entries by primary key. A pending insert appears in subsequent SELECTs immediately.

**Failure handling:** After 6 hours without successful write, the supervisor emits a `hf.persist.queue_stalled` event to honest-observe and raises the fault to the application. Writes are never silently discarded.

**The caller's two doors.** The application reaches the asynchronous path through the two acts this section already names: *deposit* and *collect*. Deposit takes a write exactly as the synchronous door takes it, hands it to the queue, and returns the ticket at once. It never waits for the write to become durable, and that is the whole of its promise. Collect takes a ticket and returns that write's outcome, waiting only on the one ticket. The synchronous door returns the outcome directly; the asynchronous pair splits the same work into a deposit that returns a ticket and a collect that returns the outcome, so the ticket the application holds between them is the unit it composes its atomicity from.

Two shapes follow, and neither is a separate rule:

- **Only a write is deposited.** A read has nothing to defer and nothing to drain. Handing a read to deposit is a refused request, not a queued one, and the queue is left as it was.
- **An unredeemable ticket is a per-ticket miss.** Collecting a ticket the queue does not hold — one never deposited, or one already collected — is answered as data that names the miss, never as a write failure. Failure is per ticket, and a ticket that names no write never had an outcome to fail.

### 8.7 Migration Events

`apply()` is an I/O boundary. Every DDL operation it executes emits `hf.persist.migration`. Schema history becomes part of the unified event log: queryable, replayable, auditable.

**`hf.persist.migration`** — emitted by `apply()` for each operation executed

```
event_type:     "hf.persist.migration"
aggregate_type: "schema"
aggregate_id:   db_id + ":" + table_name
payload: {
    db_id:        String,
    operation:    OperationType,   -- "create_table" | "add_column" | etc.
    table:        String,
    detail:       dict,            -- operation-specific detail from DiffResult
    duration_ns:  Integer,
    sql:          String,          -- the DDL statement executed
    success:      Boolean,
    fault_code:   String?,
}
```

A migration that applies 12 operations produces 12 `hf.persist.migration` events, one per operation, in execution order. This provides a complete schema change history without any separate migration tracking table.

Projection over `hf.persist.migration` answers: when was column X added? what DDL ran during last night's deployment? which table has changed most frequently?

### 8.8 Pool Events

Pool lifecycle events emit `hf.persist.pool`. Pool health is in the same queryable log as everything else.

**`hf.persist.pool`** — emitted on pool lifecycle transitions

```
event_type:     "hf.persist.pool"
aggregate_type: "pool"
aggregate_id:   db_id
payload: {
    db_id:       String,
    event:       "created" | "exhausted" | "retry" | "closed" | "error",
    pool_size:   Integer,          -- configured max connections
    active:      Integer,          -- connections in use at event time
    waiting:     Integer,          -- requests waiting for a connection
    duration_ns: Integer?,         -- for "closed": total pool uptime
    fault_code:  String?,          -- for "error" and "exhausted"
    message:     String?,
}
```

`exhausted` fires when all connections are in use and a request is queued. `retry` fires when a connection attempt fails and is retried. `error` fires for unrecoverable pool failures. All of these were previously silent or logged to stderr with no structured record. They are now first-class events.

---

## 9. Migration Workflow

The complete migration workflow, showing which steps are pure and which are I/O:

```
1. Define schema (pure)
   schema = {
       "users": {
           "columns": {
               "id":    { type: "uuid", primary_key: true, default: "gen_random_uuid()" },
               "email": { type: "text", unique: true },
           }
       }
   }

2. Inspect current database state (I/O)
   current_schema = await inspect(conn, dialect)

3. Compute diff (pure)
   result = diff(current_schema, schema)

4. Check for ambiguities (pure)
   IF result.ambiguities is non-empty:
       // Present to human. Collect decisions. Resolve and re-diff.

5. Apply (I/O)
   apply_result = await apply(result, schema, conn, dialect)
```

Steps 1 and 3 are pure functions. Steps 2 and 5 are I/O boundaries.

**No revision chain.** The schema is the source of truth. There is no `V001`, `V002`, `V003` migration history. The diff is always computed from the live database state against the current schema definition. This means:

- Branches can diverge and merge without migration conflicts.
- Rollback is computed by diffing in the opposite direction.
- The schema definition and the database are always compared directly.

### 9.1 The Inspector

`inspect(conn, dialect)` returns the **complete** live SchemaDefinition (section 4.15): tables, views, triggers, procedures, and materialized views. This is not optional. The diff is computed fresh every migration by comparing `inspect(live)` against the target, so anything the inspector fails to report is invisible to the diff — a changed view is never redefined, a stale trigger is never dropped, and a materialized view is re-created on every run until it errors. An inspector that reads only tables can migrate only tables. The inspector must round-trip every object the schema can declare.

**How it reads, without parsing SQL.** Table structure is read from the dialect's catalog — columns, types, nullability, keys, defaults — because that structure is recoverable there (SQLite's `PRAGMA table_info`, PostgreSQL's `information_schema`). Extended objects are not: a view's `query` and a trigger's `body` are opaque dialect SQL that honest-persist never parses (section 5.7), so the inspector cannot rebuild their definitions from the database's rendered DDL. Instead honest-persist keeps its own registry of the extended objects it creates:

```sql
CREATE TABLE _hp_object (
    name       TEXT PRIMARY KEY,   -- object name
    kind       TEXT NOT NULL,      -- "view" | "trigger" | "procedure"
    definition TEXT NOT NULL       -- the canonical definition (section 4.12-4.14) as JSON
)
```

Every `create`/`replace`/`drop` of a view, trigger, procedure, or materialized view keeps `_hp_object` in step: `object_registry_queries(schema, dialect)` is the pure builder of the idempotent upserts and deletes, run after `apply` in the same workflow slot as `enum_seed_queries` (section 6.1). The inspector reads `_hp_object` and reconstructs each extended object exactly from the stored JSON — a byte-exact round-trip that never depends on how the database re-renders DDL. A materialized view is stored here like any view (its `materialized`/`refresh`/`depends_on` travel in the definition); the inspector attaches its backing table and `_hp_refresh_*` triggers to it and does not report them separately (section 6.6).

**Owned objects.** honest-persist generates relational objects the application never declares — enum lookups (`_hp_enum_*`), array and map junctions (`_hp_array_*`, `_hp_map_*`), closure tables, materialized-view backing tables and their refresh triggers, and `_hp_object` itself. The inspector reconstructs these to exactly the shape `expand_schema` (section 6) produces for the same declarations, so a schema whose abstractions and extended objects already exist diffs to no operations. The catalog SQL each inspector runs is dialect-specific and implementation-defined (section 12); the contract above — a complete SchemaDefinition, extended objects via `_hp_object`, owned objects reconciled — is normative and identical across dialects.

### 9.2 Zero-Downtime Cutover

The workflow above applies a diff in place. Moving a live database to a new home — a new engine, a new host, a major restructure — without downtime is a separate, staged operation, still expressed as data and pure-planned where possible:

```
1. Bulk transfer (I/O)    -- copy existing rows to the destination in foreign-key order,
                             resumable from recorded progress.
2. Mirror (I/O)           -- dual-write: every write goes to both source and
                             destination until they converge.
3. Promote (pure + I/O)   -- switch reads to the destination once mirrored and verified.
4. Detach (I/O)           -- stop writing to the source.
```

Each phase is explicit and reversible up to promotion. The mirror writes through the same query and transaction layer as ordinary writes (section 7), so the destination is never written by a path that bypasses the library. Cutover is an operational workflow, not a schema primitive: it composes the diff/apply and query layers, it does not replace them.

The phases, their ordering, the read target of each, and the batch query are pure decisions — `cutover_phases()`, `cutover_advance(phase)`, `cutover_read_target(phase)` (the source until promotion, the destination after), `cutover_plan(schema)` (the tables in foreign-key order so a referenced table is copied before its referrers, falling back to declared order on a cycle), and `copy_batch_query(table, primary_key, after, limit)` (the next resumable batch). The only I/O is `bulk_copy_table(...)`, which copies a table in primary-key batches resumable from the last key, and `mirror_write(query, source, dest)`, which dual-writes a built query to both databases. Both go through the ordinary query layer.

---

## 10. What honest-persist Forbids

These are design violations, not style suggestions:

**No sessions.** No object that accumulates pending changes and flushes them on commit. Each operation is explicit.

**No identity maps.** Fetching the same row twice returns two dicts. They are equal if the data is equal. They are not the same object.

**No lazy loading.** A query returns what it says it returns. No attribute access triggers a second query.

The same rule says something stronger than it first appears, and it is worth stating because it was not the reason the rule was adopted. A result is fully materialized before `execute` returns, so no partially-consumed cursor ever outlives the call. There is no half-read result to still be open when the next operation runs. On engines where an in-progress statement changes what a concurrent write on the same connection means, a partially-read result held across a write can defer that write, discard it after it reported success, or abort the process outright. None of those can arise here, because the object that would have to be alive does not exist once `execute` has returned. The rule was adopted for predictable queries. It eliminates that second bug category for free, on engines that did not exist when it was written.

**No active record.** Models do not have `save()`, `delete()`, or `update()` methods. Models are data. Persistence functions are separate.

**No module-level connection state.** The pool cache is an ordinary value, threaded through as a parameter and handed back updated. It is never a global and never a singleton.

**No connection or pool in the caller's hands.** The application chooses how it wants to wait, and nothing else. No connection, no pool, no dialect, and no engine flag crosses that line. A library that hands out connections makes every engine decision the application's decision: the application must then know which journal mode is safe, which concurrency mode is a preview, and which combination silently loses writes. It also leaves an engine-specific branch nowhere to live except inside the pool, because the pool is then the outermost thing the application touches. The bug category this eliminates is an engine detail escaping into application code, where it cannot be changed without changing every caller.

**No revision chain for migrations.** The schema is the source of truth. Migrations are diffs against the live database, not against a previous migration file.

---

## 11. Conformance Requirements

A conformant honest-persist implementation must:

1. Implement `diff()` as a pure function with the set-theory algorithm in section 5.1. Same inputs, same output, always.

2. Implement `apply()` as an I/O function that refuses to run when `DiffResult.ambiguities` is non-empty.

3. Implement the dependency graph and topological sort for operation ordering. Detect cycles and return a fault.

4. Implement enum abstraction via `_hp_enum_{table}_{column}` lookup tables with FK constraints.

5. Implement `execute()` functions that return plain dicts, not model instances.

6. Implement the pool as an internal value, threaded as a parameter, never a global and never a singleton. It is never returned to the caller and never    accepted from the caller. A public function that takes or returns a    connection or a pool is a conformance failure, not a convenience (§8.1, §10).

7. Support at least one dialect. Declare which dialects are supported.

8. Emit `hf.persist.query` to honest-observe from inside `execute()` for every query. Include `sql_hash` always; include `sql` only in development mode. Emission failure must never fail the query.

9. Emit `hf.persist.migration` for every DDL operation executed by `apply()`.

10. Emit `hf.persist.pool` for pool lifecycle transitions: created, exhausted, retry, closed, error.

11. `emit_internal()` is a no-op when `observe_queries = false`. Zero overhead when disabled.

12. Declare `db_id`, `tenant_id`, and `credential` as bounded Set recognizers in the application vocabulary. honest-check enforces this via HC-P013.

13. Implement `transaction()` as specified in §7.5: several writes grouped into
    one all-or-nothing step. If any write fails, the transaction rolls back and a
    typed fault is returned with `failed_at` set to the failing write's index; on
    success all writes commit together. The framework does not mandate an isolation
    level or promise to make overlapping transactions safe — choosing isolation and
    handling concurrent writes is the application's concern.

14. Emit `hf.persist.transaction` for every transaction. Payload includes the write
    count, `outcome` (`ok | constraint_violation`), `failed_at` (when a write fails),
    `duration_ns`, and `request_id`. This is the observability surface the boundary
    uses to map fault codes to HTTP responses.

15. Implement table reconstruction (§5.5) for every (operation, dialect) pair
    that cannot be applied in place. `requires_reconstruction` is a pure lookup;
    reconstruction is a single atomic transaction; `apply()` must never silently
    skip a non-in-place operation.

16. Implement `validate_schema()` (§5.6). A schema with a dangling foreign-key
    reference, an index/constraint/primary-key naming a missing column, or a view
    depending on a missing object is rejected with a `schema_invalid` fault at
    construction — before diff or apply.

17. Enforce every declared CHECK on every supported dialect (§6.2): natively where
    supported, via a compiled row validator at the write boundary where not.
    A declared CHECK that can be neither natively enforced nor compiled is a
    construction-time fault, never a silently dropped guarantee.

18. Diff views, triggers, and procedures by the set theory of §5.7. Functions use
    replace semantics; a view's `depends_on` participates in dependency ordering.

19. For any dialect that detects write conflicts at commit, absorb the conflict at
    the boundary (§7.7): re-run the identical unit, bounded; classify by the
    dialect's declared retryable set, never by conditionals over driver text; never
    retry a constraint violation; type the exhausted fault as contention; and emit
    every retry. A conflict abort must not reach application code, and its
    frequency must not be hidden from operators. Count first-attempt success
    separately from eventual success: the first degrades while the second still
    reads as perfect, so only the first gives warning. The bound is declared beside
    the retryable set, never written as a literal in the retry loop, and the
    declaration records the contention level at which the bound was verified.

20. Offer the synchronous path, the asynchronous path, or both, and declare which
    (§8.6). The application's only choice at this boundary is which of them it
    wants. An asynchronous surface requires the write queue; a synchronous-only
    implementation omits it and provides no queue of its own. Contention
    exhaustion is a declared outcome of a write on either path, not an
    exceptional condition.

**HC-P013 — Unbounded database routing key**

Severity: Error

`db_id`, `tenant_id`, or `credential` appears in a manifest binding backed by a predicate recognizer rather than a bounded Set. An unbounded routing key allows arbitrary database identifiers to reach the pool layer. The vocabulary is the whitelist; a predicate bypasses it.

```
FUNCTION check_HC_P013(vocabulary, binding):
    routing_keys = {"db_id", "tenant_id", "credential"}

    FOR EACH (type_name, slot) IN binding:
        IF slot IN routing_keys:
            recognizer = vocabulary.base_types.get(type_name)
            IF recognizer is a predicate:
                EMIT error(HC-P013, type_name,
                    f"Routing key '{slot}' is bound to predicate recognizer
                      '{type_name}' — use a bounded Set recognizer instead")
```

Implementations may omit the multi-tenant manager, the type abstractions of sections 6.3-6.5 (hierarchy, arrays and maps, ranges), and the zero-downtime cutover of section 9.2. An implementation may also offer only the synchronous path, in which case it omits the write queue (§8.6) and declares that it has no asynchronous surface. It may not offer an asynchronous surface without the queue: the ticket is a claim on a write held as data, and there is nothing to hold it. The boundary conflict retry of §7.7 is not covered by any of this — it is required on both paths for every dialect that detects conflicts at commit, because a query is already data (§7.2) and re-running it needs no queue. These are optional extensions; implementations must declare which they support. Enum abstraction (section 6.1) and CHECK enforcement (section 6.2) are not optional — they are cross-dialect correctness guarantees.

---

### 11.1 Replication conformance fixture

This section applies to an implementation that declares a replication channel.

**Local only.** Every replication law runs against a disposable primary that the fixture starts on the loopback address. No automated path uses another primary. Automated paths are a direct suite run, a full or affected test run, a coverage run, a commit hook and a mutation campaign. The fixture reads no credential, no environment file and no vendor account, and it has no fallback that does. The runner removes the engine vendor's settings from the environment of the suite and points the home and configuration directories at a private directory, before it loads the driver. A server, driver or probe process that the fixture starts receives only an explicit environment: the program search path, private home, configuration and temporary directories, and a fixed locale. It inherits nothing else. No path falls back to a credential when a local step fails. A replication address is `http://127.0.0.1:<port>` with an empty token. A refusal case uses a loopback address with no listener or a name under `.invalid`.

**Configured server program.** The operator names the server program in `HONEST_SYNC_SERVER` as an absolute path. The fixture starts that file and no other. It does not search the program search path, a home directory or a vendor install directory, and it neither adopts nor starts a server it was not configured to start. Preflight refuses an unset value, and refuses a value that is not an absolute path to an executable regular file whose help names the sync server option. The check proves what the file offers and does not pin its content. Until the listener assumptions are verified, the fixture runs no configured program, not even for its help, and refuses with a fixture fault.

**One primary per law and per job.** The suite lists its replication laws by identifier in `conformance/replication_laws.json`. Each listed law gets its own primary and its own data directory. No two laws and no two jobs share a primary, a data directory or primary data. A replication law that is not listed receives no primary and fails.

**Owned endpoint.** A free port and a successful connection do not prove ownership. An endpoint is owned when the process that the fixture started is still running and is the only process listening on the port, as reported by the operating system. The fixture checks this before it hands out the address and again before it stops the server. When the first check finds another listener or an exited process, the fixture stops its own process and tries another port, at most five times. When the fixture cannot read the listeners, it hands out no address.

**Preflight.** Before the first law of any kind runs, the fixture finds the replication driver, verifies the configured server program, starts one primary, proves ownership, sends one row from one replica through the primary to a second replica and removes the primary. Preflight calls the engine's replication driver and calls no function of the module under test. When preflight fails, no law runs and nothing is reported as skipped or passed.

**Law list.** The suite hands the fixture every law it has, each with its identifier. `replication_laws.json` alone decides which of them replicate. An empty list, a repeated identifier or a listed name with no law is a fixture fault, and no law runs.

**Interrupted standalone run.** SIGINT or SIGTERM ends a running law, runs no further law, stops every server and exits 2. SIGKILL is the stated limit.

**Campaign job.** Inside a mutation job the suite starts no server. Before any law it accepts its addresses only when there is exactly one distinct loopback address for each replication law and a place to name the current law. Each law is handed its own address and no other. The runner names a law before it runs it and does not run a law it could not name. A refused intake or a failed naming exits 2. A standalone run started in mutation mode also exits 2 and runs nothing.

**Failure classes.** A standalone run exits 0 when every law passed, 1 when a law failed and 2 for a fixture fault. A fixture fault is a failed preflight, a primary that could not be started or owned, an owned endpoint that was lost, or a failed removal. A fixture fault outranks a law failure. In a mutation campaign the rules of honest-test section 9.6 apply.

**Failing law.** Each law has a stable identifier of 1 to 128 characters from `a-z`, `0-9` and `_`. The runner names the law before it runs it, and every failure line names that identifier.

**Required coverage.** The local fixture keeps these observations, each made with the real driver and the module's own channel functions: a first push on an empty copy brings down the primary's schema and rows; a row written on one replica is pushed and then pulled by a fresh replica; an open with a primary holds a channel and registers for shutdown; a free turn whose push succeeds goes on to pull; a shutdown pushes each registered database; an unreachable primary yields a refused push and a refused pull; an unmakeable local path yields a refused open. A replication law is never skipped.

## 12. What This Spec Does Not Cover

- The exact SQL generation for each dialect (dialect-specific, not language-agnostic) — including the exact SQL of table reconstruction (section   5.5) and of the abstraction expansions (section 6); their *strategies* are   language-agnostic and in-spec, only the SQL is dialect-specific
- The Pydantic loader (Python-specific, not part of the core pattern)
- The CLI (`declaro diff`, `declaro apply`) — tooling, not the library
- The SQLAlchemy-style query API — compatibility shim, not core pattern
- The inspector's catalog SQL (which system tables each dialect reads) — implementation-defined per dialect. Its *contract* is normative and in-spec (section 9.1): a complete SchemaDefinition,   extended objects reconstructed from the `_hp_object` registry, owned objects reconciled
- Native dialect specializations (PostgreSQL native enums and array types, PRAGMA emulation for engines lacking introspection) — optimizations behind the   dialect-agnostic abstractions of section 6
