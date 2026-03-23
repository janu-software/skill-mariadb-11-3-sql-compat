# MariaDB 11.3 SQL Compatibility Skill

Portable guardrails for AI-assisted SQL work that must stay compatible with MariaDB 11.3.

This repository is intentionally model-agnostic. The core instructions live in [SKILL.md](./SKILL.md), the compatibility reference lives in [references/mariadb-11-3-compatibility.md](./references/mariadb-11-3-compatibility.md), and the local checker lives in [scripts/check_mariadb_11_3_sql_compat.py](./scripts/check_mariadb_11_3_sql_compat.py).

## What it does

- Blocks common cross-dialect mistakes before they ship.
- Steers generated SQL toward documented MariaDB 11.3 syntax.
- Flags frequent incompatibilities such as PostgreSQL `ON CONFLICT`, `UPDATE ... FROM`, `WITH ... UPDATE`, `WITH ... DELETE`, PostgreSQL `::type` casts, identity syntax, and bracket-quoted identifiers.
- Provides a compact reference map back to official MariaDB documentation.

## Repository layout

- [SKILL.md](./SKILL.md): Core instructions for the AI model.
- [references/mariadb-11-3-compatibility.md](./references/mariadb-11-3-compatibility.md): Version gates, rewrite rules, and MariaDB source links.
- [scripts/check_mariadb_11_3_sql_compat.py](./scripts/check_mariadb_11_3_sql_compat.py): Heuristic checker for changed files or rendered SQL.
- [agents/openai.yaml](./agents/openai.yaml): Optional OpenAI/Codex UI metadata.

## Use it with any AI tool

### Tools with native skill support

Install or reference this directory as a skill and invoke `mariadb-11-3-sql-compat`.

### Tools without native skill support

Use [SKILL.md](./SKILL.md) as the reusable instruction file:

1. Attach or paste `SKILL.md` into your system prompt, project instructions, or agent memory.
2. Keep the reference file available so the model can confirm syntax and version gates when needed.
3. Expose the checker script as a local tool when the agent can run commands.

## Run the checker

Scan changed files or directories:

```bash
python3 scripts/check_mariadb_11_3_sql_compat.py path/to/file.sql path/to/project
```

Scan rendered SQL from stdin:

```bash
printf '%s\n' "INSERT INTO t (id) VALUES (1) ON CONFLICT (id) DO NOTHING" | \
python3 scripts/check_mariadb_11_3_sql_compat.py -
```

The checker is heuristic. Treat [references/mariadb-11-3-compatibility.md](./references/mariadb-11-3-compatibility.md) and the linked MariaDB documentation as the source of truth for edge cases.

## Publishing notes

- The skill content is portable; only `agents/openai.yaml` is OpenAI-specific, and it is optional.
- The repository is safe to vendor into another skill system or prompt library without changing the core instructions.
