from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

TABLE_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
DEFAULT_TABLES = (
    "recruitment_orders",
    "army_path_steps",
    "armies",
    "buildings",
    "territories",
    "players",
    "worlds",
    "password_reset_tokens",
    "email_verification_tokens",
    "users",
)


def quote_identifier(value: str) -> str:
    if not TABLE_NAME_PATTERN.fullmatch(value):
        raise ValueError(f"Invalid table name: {value}")
    return f'"{value}"'


def clean_database(db_file: Path, tables: tuple[str, ...]) -> None:
    if not db_file.is_file():
        raise FileNotFoundError(f"Database file not found: {db_file}")

    with sqlite3.connect(db_file) as connection:
        existing_tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        missing_tables = [table for table in tables if table not in existing_tables]
        if missing_tables:
            missing = ", ".join(missing_tables)
            raise RuntimeError(f"Missing expected table(s) in {db_file}: {missing}")

        connection.execute("PRAGMA foreign_keys = ON")
        for table in tables:
            connection.execute(f"DELETE FROM {quote_identifier(table)}")

        if "sqlite_sequence" in existing_tables:
            placeholders = ", ".join("?" for _ in tables)
            connection.execute(
                f"DELETE FROM sqlite_sequence WHERE name IN ({placeholders})",
                tables,
            )

        connection.commit()


def main() -> int:
    db_file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("backend/app.db")
    tables = tuple(sys.argv[2:]) or DEFAULT_TABLES

    try:
        clean_database(db_file, tables)
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1

    print(f"Cleared data from {db_file}: {', '.join(tables)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
