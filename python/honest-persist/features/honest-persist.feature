Feature: SQLite schema migration

  Scenario: validate_schema lists missing foreign key constraint index and view references
    Given the SQLite migration controls
    Then the function lists missing foreign key constraint index and view references

  Scenario: expand_schema realizes enum columns as foreign keys to text lookup tables
    Given the SQLite migration controls
    Then the function realizes enum columns as foreign keys to text lookup tables

  Scenario: compile_check checks a comparison boundary and SQL NULL and refuses an invalid expression
    Given the SQLite migration controls
    Then the function checks a comparison boundary and SQL NULL and refuses an invalid expression

  Scenario: enum_seed_queries plans idempotent inserts of declared enum members
    Given the SQLite migration controls
    Then the function plans idempotent inserts of declared enum members

  Scenario: _enum_cleanup_queries removes obsolete enum members when no row uses them
    Given the SQLite migration controls
    Then the function removes obsolete enum members when no row uses them

  Scenario: diff orders dependencies and returns an empty plan after SQLite inspection
    Given the SQLite migration controls
    Then the function orders dependencies and returns an empty plan after SQLite inspection

  Scenario: apply verifies foreign keys before committing a rebuilt SQLite table
    Given the SQLite migration controls
    Then the function verifies foreign keys before committing a rebuilt SQLite table

  Scenario: _sqlite_default reads the declared SQLite default into a schema value
    Given the SQLite migration controls
    Then the function reads the declared SQLite default into a schema value

  Scenario: _sqlite_definition restores the relational SQLite definitions for planning
    Given the SQLite migration controls
    Then the function restores the relational SQLite definitions for planning

  Scenario: _flat_check spells a supported comparison as a native CHECK
    Given the SQLite migration controls
    Then the function spells a supported comparison as a native CHECK

  Scenario: _open_sqlite_writer enables SQLite foreign key enforcement on the writer
    Given the SQLite migration controls
    Then the function enables SQLite foreign key enforcement on the writer

  Scenario: _on_sqlite_together restores enforcement after successful and rejected SQLite reconstruction
    Given the SQLite migration controls
    Then the function restores enforcement after successful and rejected SQLite reconstruction

  Scenario: _schema_records reads a tables-only map as a Schema
    Given a schema with map-based column and table definitions
    Then the function reads the declarations into the package Schema

  Scenario: requires_reconstruction recognizes SQLite operations that rebuild a table
    Given alter column and create table operations
    Then the function recognizes the SQLite alter and leaves the create direct

  Scenario: _apply_migration_plan rejects a failed migration before committing changes
    Given a migration that would orphan a SQLite foreign key
    Then the function rolls back the attempted changes
