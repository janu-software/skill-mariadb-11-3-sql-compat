#!/usr/bin/env python3
"""
Heuristic checker for common MariaDB 11.3 SQL incompatibilities.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path


DEFAULT_EXTENSIONS = {
    ".sql",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".vue",
    ".mjs",
    ".cjs",
    ".mts",
    ".cts",
}

KEYWORDS_AFTER_DELETE_TABLE = {
    "PARTITION",
    "FOR",
    "WHERE",
    "ORDER",
    "LIMIT",
    "RETURNING",
    "USING",
}


@dataclass(frozen=True)
class Token:
    text: str
    start: int


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    title: str
    detail: str
    rewrite: str
    sources: tuple[str, ...]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "paths",
        nargs="+",
        help="Files or directories to scan, or '-' to read SQL from stdin.",
    )
    parser.add_argument(
        "--stdin-name",
        default="<stdin>",
        help="Display name to use when reading from stdin.",
    )
    parser.add_argument(
        "--extensions",
        default=",".join(sorted(DEFAULT_EXTENSIONS)),
        help="Comma-separated file extensions to scan in directories.",
    )
    return parser.parse_args()


def iter_paths(raw_paths: list[str], extensions: set[str]) -> list[tuple[str, str]]:
    payloads: list[tuple[str, str]] = []
    for raw_path in raw_paths:
        if raw_path == "-":
            payloads.append(("-", sys.stdin.read()))
            continue

        path = Path(raw_path)
        if not path.exists():
            raise FileNotFoundError(f"Path not found: {raw_path}")

        if path.is_file():
            payloads.append((str(path), path.read_text(encoding="utf-8", errors="replace")))
            continue

        for child in sorted(path.rglob("*")):
            if child.is_file() and child.suffix.lower() in extensions:
                payloads.append((str(child), child.read_text(encoding="utf-8", errors="replace")))

    return payloads


def line_number(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def scan_statement_boundaries(text: str) -> list[tuple[int, int]]:
    boundaries: list[tuple[int, int]] = []
    depth = 0
    start = 0
    i = 0
    length = len(text)

    while i < length:
        char = text[i]
        nxt = text[i + 1] if i + 1 < length else ""

        if char == "'" or char == '"' or char == "`":
            quote = char
            i += 1
            while i < length:
                if text[i] == "\\" and quote != "`" and i + 1 < length:
                    i += 2
                    continue
                if text[i] == quote:
                    if quote in {"'", '"'} and i + 1 < length and text[i + 1] == quote:
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            continue

        if char == "-" and nxt == "-":
            i += 2
            while i < length and text[i] != "\n":
                i += 1
            continue

        if char == "#":
            i += 1
            while i < length and text[i] != "\n":
                i += 1
            continue

        if char == "/" and nxt == "*":
            i += 2
            while i + 1 < length and not (text[i] == "*" and text[i + 1] == "/"):
                i += 1
            i += 2
            continue

        if char == "(":
            depth += 1
        elif char == ")" and depth > 0:
            depth -= 1
        elif char == ";" and depth == 0:
            boundaries.append((start, i + 1))
            start = i + 1

        i += 1

    if text[start:].strip():
        boundaries.append((start, length))

    return boundaries


def tokenize_top_level(statement: str) -> list[Token]:
    tokens: list[Token] = []
    depth = 0
    i = 0
    length = len(statement)

    while i < length:
        char = statement[i]
        nxt = statement[i + 1] if i + 1 < length else ""

        if char in {" ", "\t", "\r", "\n"}:
            i += 1
            continue

        if char == "-" and nxt == "-":
            i += 2
            while i < length and statement[i] != "\n":
                i += 1
            continue

        if char == "#":
            i += 1
            while i < length and statement[i] != "\n":
                i += 1
            continue

        if char == "/" and nxt == "*":
            i += 2
            while i + 1 < length and not (statement[i] == "*" and statement[i + 1] == "/"):
                i += 1
            i += 2
            continue

        if char == "'" or char == '"':
            quote = char
            i += 1
            while i < length:
                if statement[i] == "\\" and i + 1 < length:
                    i += 2
                    continue
                if statement[i] == quote:
                    if i + 1 < length and statement[i + 1] == quote:
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            continue

        if char == "`":
            start = i
            i += 1
            while i < length and statement[i] != "`":
                i += 1
            value = statement[start + 1 : i] if i <= length else ""
            if depth == 0:
                tokens.append(Token(value, start))
            i += 1
            continue

        if char == "(":
            if depth == 0:
                tokens.append(Token(char, i))
            depth += 1
            i += 1
            continue

        if char == ")":
            if depth > 0:
                depth -= 1
            if depth == 0:
                tokens.append(Token(char, i))
            i += 1
            continue

        if depth == 0 and char in {".", ",", ";"}:
            tokens.append(Token(char, i))
            i += 1
            continue

        if depth == 0 and (char.isalpha() or char == "_"):
            start = i
            i += 1
            while i < length and (statement[i].isalnum() or statement[i] in {"_", "$"}):
                i += 1
            tokens.append(Token(statement[start:i], start))
            continue

        i += 1

    return tokens


def first_regex_line(
    full_text: str,
    statement: str,
    pattern: re.Pattern[str],
    base_offset: int,
) -> int | None:
    match = pattern.search(statement)
    if not match:
        return None
    return line_number(full_text, base_offset + match.start())


def analyze_statement(
    path: str,
    full_text: str,
    statement: str,
    start_offset: int,
) -> list[Finding]:
    findings: list[Finding] = []
    tokens = tokenize_top_level(statement)
    words = [token.text.upper() for token in tokens if token.text not in {".", ",", ";", "(", ")"}]

    if not words:
        return findings

    word_tokens = [token for token in tokens if token.text not in {".", ",", ";", "(", ")"}]

    for index in range(len(words) - 1):
        if words[index] == "ON" and words[index + 1] == "CONFLICT":
            findings.append(
                Finding(
                    path=path,
                    line=line_number(full_text, start_offset + word_tokens[index].start),
                    title="PostgreSQL ON CONFLICT",
                    detail="MariaDB 11.3 documents INSERT upsert syntax as ON DUPLICATE KEY UPDATE, not ON CONFLICT.",
                    rewrite="Use INSERT ... ON DUPLICATE KEY UPDATE or INSERT IGNORE.",
                    sources=(
                        "https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/inserting-loading-data/insert",
                    ),
                )
            )
            break

    if words[0] == "WITH":
        for index in range(1, len(words)):
            if words[index] in {"SELECT", "INSERT", "REPLACE"}:
                break
            if words[index] in {"UPDATE", "DELETE"}:
                findings.append(
                    Finding(
                        path=path,
                        line=line_number(full_text, start_offset + word_tokens[index].start),
                        title=f"CTE-driven {words[index]} requires newer MariaDB",
                        detail=f"MariaDB documents top-level WITH ... {words[index]} syntax from 12.3, not from 11.3.",
                        rewrite="Rewrite with joins, subqueries, or a separate derived-table statement compatible with MariaDB 11.3.",
                        sources=(
                            "https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/changing-deleting-data/update",
                            "https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/changing-deleting-data/delete",
                            "https://mariadb.com/docs/release-notes/community-server/12.3/mariadb-12.3-changes-and-improvements",
                        ),
                    )
                )
                break

    if words[0] == "UPDATE":
        seen_set = False
        for index in range(1, len(words)):
            if words[index] == "SET":
                seen_set = True
                continue
            if seen_set and words[index] == "FROM":
                findings.append(
                    Finding(
                        path=path,
                        line=line_number(full_text, start_offset + word_tokens[index].start),
                        title="PostgreSQL UPDATE ... FROM",
                        detail="MariaDB 11.3 documents UPDATE table_reference(s) SET ..., with joined tables placed before SET.",
                        rewrite="Move joined tables into the UPDATE table_references section and keep SET after the joined references.",
                        sources=(
                            "https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/changing-deleting-data/update",
                            "https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/selecting-data/joins/join-syntax",
                        ),
                    )
                )
                break

    if len(words) >= 2 and words[0] == "DELETE" and words[1] == "FROM":
        token_index = 2
        while token_index + 2 < len(tokens) and tokens[token_index + 1].text == ".":
            token_index += 2

        if token_index + 1 < len(tokens):
            next_token = tokens[token_index + 1]
            next_word = next_token.text.upper()
            if next_word == "AS" and token_index + 2 < len(tokens):
                alias_token = tokens[token_index + 2]
                findings.append(
                    Finding(
                        path=path,
                        line=line_number(full_text, start_offset + next_token.start),
                        title="Single-table DELETE alias is too new",
                        detail="MariaDB documents DELETE FROM tbl_name AS alias only from 11.6 onward.",
                        rewrite="Remove the alias from single-table DELETE or rewrite as a multi-table DELETE using FROM/USING table_references.",
                        sources=(
                            "https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/changing-deleting-data/delete",
                        ),
                    )
                )
            elif (
                next_token.text not in {".", ",", ";", "(", ")"}
                and next_word not in KEYWORDS_AFTER_DELETE_TABLE
            ):
                findings.append(
                    Finding(
                        path=path,
                        line=line_number(full_text, start_offset + next_token.start),
                        title="Single-table DELETE alias is too new",
                        detail="MariaDB documents DELETE FROM tbl_name alias only from 11.6 onward.",
                        rewrite="Remove the alias from single-table DELETE or rewrite as a multi-table DELETE using FROM/USING table_references.",
                        sources=(
                            "https://mariadb.com/docs/server/reference/sql-statements/data-manipulation/changing-deleting-data/delete",
                        ),
                    )
                )

    cast_line = first_regex_line(
        full_text,
        statement,
        re.compile(r"::\s*[A-Za-z_][A-Za-z0-9_]*"),
        start_offset,
    )
    if cast_line is not None:
        findings.append(
            Finding(
                path=path,
                line=cast_line,
                title="PostgreSQL :: cast",
                detail="MariaDB 11.3 compatibility is safer with CAST(expr AS type) than PostgreSQL-style :: casts.",
                rewrite="Rewrite expr::type as CAST(expr AS type).",
                sources=(
                    "https://mariadb.com/docs/server/reference/sql-statements/data-definition/create/create-table",
                ),
            )
        )

    identity_line = first_regex_line(
        full_text,
        statement,
        re.compile(r"\bGENERATED\s+(?:ALWAYS\s+)?AS\s+IDENTITY\b", re.IGNORECASE),
        start_offset,
    )
    if identity_line is not None:
        findings.append(
            Finding(
                path=path,
                line=identity_line,
                title="PostgreSQL identity syntax",
                detail="This skill uses MariaDB 11.3 identity forms documented as AUTO_INCREMENT or SERIAL.",
                rewrite="Use AUTO_INCREMENT or SERIAL.",
                sources=(
                    "https://mariadb.com/docs/server/reference/data-types/auto_increment",
                ),
            )
        )

    bracket_identifier_line = first_regex_line(
        full_text,
        statement,
        re.compile(r"\[[A-Za-z_][A-Za-z0-9_$# ]*\]"),
        start_offset,
    )
    if bracket_identifier_line is not None:
        findings.append(
            Finding(
                path=path,
                line=bracket_identifier_line,
                title="Bracket-quoted identifier requires MSSQL mode",
                detail="MariaDB documents square-bracket identifier quoting only when the MSSQL SQL_MODE flag is enabled.",
                rewrite="Use bare identifiers or backticks unless MSSQL mode is explicitly enabled.",
                sources=(
                    "https://mariadb.com/docs/server/reference/sql-structure/sql-language-structure/identifier-names",
                    "https://mariadb.com/docs/server/server-management/variables-and-modes/sql-mode",
                ),
            )
        )

    return findings


def analyze_text(path: str, text: str) -> list[Finding]:
    findings: list[Finding] = []
    for start, end in scan_statement_boundaries(text):
        statement = text[start:end]
        if statement.strip():
            findings.extend(analyze_statement(path, text, statement, start))
    return findings


def main() -> int:
    args = parse_args()
    extensions = {
        suffix if suffix.startswith(".") else f".{suffix}"
        for suffix in (item.strip().lower() for item in args.extensions.split(","))
        if suffix
    }

    try:
        payloads = iter_paths(args.paths, extensions)
    except FileNotFoundError as error:
        print(error, file=sys.stderr)
        return 2

    all_findings: list[Finding] = []
    for raw_path, text in payloads:
        display_path = args.stdin_name if raw_path == "-" else raw_path
        all_findings.extend(analyze_text(display_path, text))

    if not all_findings:
        print("No MariaDB 11.3 compatibility findings.")
        return 0

    for finding in all_findings:
        print(f"{finding.path}:{finding.line}: {finding.title}")
        print(f"  Problem: {finding.detail}")
        print(f"  Rewrite: {finding.rewrite}")
        print(f"  Sources: {', '.join(finding.sources)}")

    print(f"\nFound {len(all_findings)} compatibility issue(s).")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
