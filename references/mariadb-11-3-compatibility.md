# MariaDB 11.3 Compatibility Reference

## Scope

This guide uses MariaDB 11.3 as the compatibility baseline. MariaDB 11.6 and 12.3 introduce syntax that is not safe to assume on 11.3, so treat those features as incompatible unless the task explicitly targets a newer server.

## Primary Sources

- [MariaDB 11.3 Changes & Improvements](https://mariadb.com/kb/en/what-is-mariadb-113/)  
  Confirms the target server series used by this skill.
- [SQL Statements](https://mariadb.com/docs/server/reference/sql-statements)  
  Canonical entry point for MariaDB statement syntax.
- [SQL Structure](https://mariadb.com/docs/server/reference/sql-structure)  
  Canonical entry point for identifiers, literals, and structural SQL rules.
- [SQL_MODE](https://mariadb.com/docs/server/server-management/variables-and-modes/sql-mode)  
  Documents default `sql_mode`, `ANSI_QUOTES`, `MSSQL`, and other compatibility switches.
- [Identifier Names](https://mariadb.com/docs/server/reference/sql-structure/sql-language-structure/identifier-names)  
  Confirms backticks as the default quoting form; double quotes require `ANSI_QUOTES`; brackets require `MSSQL`.
- [Reserved Words](https://mariadb.com/docs/server/reference/sql-structure/sql-language-structure/reserved-words)  
  Canonical reserved-word list for MariaDB syntax.
- [CREATE TABLE](https://mariadb.com/docs/server/reference/sql-statements/data-definition/create/create-table)  
  Canonical DDL syntax for table definitions and constraints.
- [AUTO_INCREMENT](https://mariadb.com/docs/server/reference/data-types/auto_increment)  
  Canonical identity-column mechanism for MariaDB; `SERIAL` is an alias for `BIGINT UNSIGNED NOT NULL AUTO_INCREMENT UNIQUE`.
- [JSON Data Type](https://mariadb.com/docs/server/reference/data-types/string-data-types/json)  
  Confirms that MariaDB `JSON` is an alias for `LONGTEXT COLLATE utf8mb4_bin`, not MySQL's binary JSON storage format.
- [UUID Data Type](https://mariadb.com/kb/en/uuid-data-type/)  
  Confirms `UUID` type support from MariaDB 10.7 onward, so it is valid on 11.3.
- [INSERT](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/inserting-loading-data/insert)  
  Canonical insert syntax, including `ON DUPLICATE KEY UPDATE` and `RETURNING`.
- [INSERT...RETURNING](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/inserting-loading-data/insertreturning)  
  Confirms `INSERT ... RETURNING` support from MariaDB 10.5.
- [UPDATE](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/changing-deleting-data/update)  
  Canonical `UPDATE table_reference(s) SET ...` syntax; CTE-driven `UPDATE` is documented as MariaDB 12.3+.
- [DELETE](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/changing-deleting-data/delete)  
  Canonical delete syntax; single-table `AS alias` is documented as MariaDB 11.6+; CTE-driven `DELETE` is documented as MariaDB 12.3+.
- [WITH](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/selecting-data/common-table-expressions/with)  
  Canonical `WITH [RECURSIVE] ... SELECT ...` syntax for CTE reads.
- [JOIN Syntax](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/selecting-data/joins/join-syntax)  
  Canonical `table_references` syntax used by `SELECT`, multi-table `UPDATE`, and multi-table `DELETE`.
- [SELECT ... OFFSET ... FETCH](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/selecting-data/select-offset-fetch)  
  Confirms standard pagination syntax is available from MariaDB 10.6, therefore safe on 11.3.
- [INTERSECT](https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/selecting-data/joins-subqueries/intersect)  
  Confirms `INTERSECT` and `EXCEPT` support from MariaDB 10.3.
- [MariaDB 12.3 Changes & Improvements](https://mariadb.com/docs/release-notes/community-server/12.3/mariadb-12.3-changes-and-improvements)  
  Explicitly notes `UPDATE`/`DELETE` reading from a CTE as a 12.3 feature, which makes it version-incompatible with 11.3.

## Compatibility Rules

### Identifiers and Quoting

- Use bare identifiers when possible.
- Use backticks when quoting is required.
- Only use double-quoted identifiers when `ANSI_QUOTES` is explicitly enabled.
- Only use square-bracket quoting when `MSSQL` mode is explicitly enabled.
- If a name is reserved, quote it or rename it.

### DDL

- Use `CREATE TABLE` syntax from the MariaDB reference, not PostgreSQL or SQL Server variants.
- Use `AUTO_INCREMENT` or `SERIAL` for identity columns on 11.3.
- `JSON` is valid on 11.3, but behaves as a validated text alias rather than MySQL binary JSON.
- `UUID` is valid on 11.3 because MariaDB documents it from 10.7 onward.

### INSERT

- Use `INSERT ... VALUES`, `INSERT ... SET`, or `INSERT ... SELECT`.
- For upsert behavior, use `ON DUPLICATE KEY UPDATE` or `INSERT IGNORE`.
- `INSERT ... RETURNING` is safe on 11.3.

### UPDATE

- Use `UPDATE table_reference SET ...` for single-table updates.
- Use `UPDATE table_references SET ...` for multi-table updates.
- Put joined tables in the `table_references` section before `SET`.
- Do not rely on top-level `WITH ... UPDATE` on 11.3; MariaDB documents that syntax from 12.3.

### DELETE

- Use single-table `DELETE FROM tbl_name ...` or multi-table `DELETE ... FROM/USING table_references`.
- Do not rely on single-table `DELETE FROM tbl_name AS alias` on 11.3; MariaDB documents that form from 11.6.
- Do not rely on top-level `WITH ... DELETE` on 11.3; MariaDB documents that syntax from 12.3.

### SELECT and Set Operations

- `WITH ... SELECT` and recursive CTEs are valid on 11.3.
- `OFFSET ... FETCH` is valid on 11.3 because MariaDB documents it from 10.6.
- `UNION`, `INTERSECT`, and `EXCEPT` are valid on 11.3 because MariaDB documents `INTERSECT` and `EXCEPT` from 10.3.

## Inferred Rewrites for Foreign Dialects

These are compatibility inferences based on the official MariaDB syntax pages above. The MariaDB references document the allowed 11.3 forms, so any conflicting foreign-dialect construct should be rewritten into one of those forms.

- PostgreSQL `ON CONFLICT`  
  Rewrite as `ON DUPLICATE KEY UPDATE` or `INSERT IGNORE`.
- PostgreSQL `UPDATE ... FROM`  
  Rewrite as `UPDATE joined_table_references SET ...`.
- PostgreSQL `WITH ... UPDATE` / `WITH ... DELETE`  
  Rewrite to derived tables, joins, or subqueries that fit MariaDB 11.3 syntax.
- PostgreSQL `expr::type`  
  Rewrite as `CAST(expr AS type)`.
- PostgreSQL `GENERATED ALWAYS AS IDENTITY`  
  Rewrite as `AUTO_INCREMENT` or `SERIAL`.

## Validation Pattern

1. Identify the main statement family.
2. Verify the syntax family in the linked MariaDB reference page.
3. Check version gates for anything involving aliases, CTE writes, or new data types.
4. Run the local checker on edited files.
5. If the checker is silent but the statement still looks cross-dialect, fall back to the reference links above and compare the exact syntax form.
