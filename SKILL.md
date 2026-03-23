---
name: mariadb-11-3-sql-compat
description: Guard MariaDB 11.3 SQL compatibility when an AI assistant writes, reviews, refactors, or validates SQL in migrations, schema changes, raw query strings, prepared statements, or generated SQL. Use whenever SQL must emit or approve SQL that must run on MariaDB 11.3 and must avoid PostgreSQL, SQL Server, SQLite, Oracle-mode-only, or newer MariaDB 11.6+/12.3+ syntax.
---

# MariaDB 11.3 SQL Guard

## Goal

Keep SQL aligned with MariaDB 11.3 syntax and behavior. Prefer documented MariaDB forms, reject version-gated features newer than 11.3, and translate foreign-dialect constructs before finalizing code.

If the host tool does not support native skills, load this file as task instructions and keep the bundled reference and checker available.

## Quick Workflow

1. Classify the task as DDL, DML, or SQL review.
2. Read [references/mariadb-11-3-compatibility.md](references/mariadb-11-3-compatibility.md) when syntax, version support, quoting, or data-type behavior is in doubt.
3. Rewrite foreign-dialect constructs into documented MariaDB 11.3 forms before touching application code.
4. Run `python3 scripts/check_mariadb_11_3_sql_compat.py <paths...>` on changed SQL-bearing files, or pipe a rendered query to stdin with `python3 scripts/check_mariadb_11_3_sql_compat.py -`.
5. Treat checker output as heuristic. For complex statements, use the bundled reference as the source of truth.

## Rewrite Rules

- Use backticks only when quoting is required. Do not use double quotes for identifiers unless the task explicitly says `ANSI_QUOTES` is enabled. Do not use square brackets unless the task explicitly says `MSSQL` mode is enabled.
- Use `INSERT ... ON DUPLICATE KEY UPDATE` or `INSERT IGNORE` for upsert-style flows. Do not emit PostgreSQL `ON CONFLICT`.
- Use `UPDATE table_references SET ...` with joins in the `table_references` section. Do not emit PostgreSQL `UPDATE ... FROM`.
- Use `WITH ... SELECT` for CTE reads. Do not emit `WITH ... UPDATE` or `WITH ... DELETE`; those are newer than MariaDB 11.3.
- Do not alias single-table `DELETE FROM tbl AS t ...`; that form is only documented from MariaDB 11.6. Rewrite to unaliased single-table delete or multi-table delete syntax.
- For identity columns, prefer `AUTO_INCREMENT` or `SERIAL`; do not assume PostgreSQL `GENERATED ... AS IDENTITY`.
- Treat `JSON` as MariaDB's alias type, not MySQL's binary JSON implementation.
- Quote or rename reserved words instead of assuming another dialect's escaping rules.
- If project instructions are stricter than MariaDB 11.3, follow the project instructions.

## Checker

The checker lives at [scripts/check_mariadb_11_3_sql_compat.py](scripts/check_mariadb_11_3_sql_compat.py).

It currently flags high-signal patterns that regularly leak in from other dialects:

- `ON CONFLICT`
- top-level `UPDATE ... FROM`
- top-level `WITH ... UPDATE`
- top-level `WITH ... DELETE`
- single-table `DELETE FROM ... AS alias`
- PostgreSQL casts with `::type`
- PostgreSQL identity syntax
- bracket-quoted identifiers

The checker does not prove correctness. If the SQL is generated dynamically, validate the final rendered SQL, not just the template fragment.

## Source Map

Read [references/mariadb-11-3-compatibility.md](references/mariadb-11-3-compatibility.md) when you need:

- statement syntax or version gates
- quoting rules or reserved words
- data type behavior for `JSON`, `UUID`, `AUTO_INCREMENT`, or `SERIAL`
- documented MariaDB alternatives for foreign-dialect syntax

## Output Expectations

- In reviews, identify the incompatible fragment, explain why it is not valid for MariaDB 11.3, and provide the MariaDB form to use instead.
- In implementations, emit MariaDB 11.3 SQL directly instead of showing multiple dialects unless the user asks for a comparison.
- If compatibility depends on `SQL_MODE` and the task does not specify it, assume MariaDB 11.3 with the default `sql_mode` documented by MariaDB.
