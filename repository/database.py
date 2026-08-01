from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from repository.symbols import SymbolResult


class RepositoryDatabase:
    """Persistent SQLite storage for the DOOM repository index."""

    DATABASE_NAME = "index.db"

    def __init__(self, workspace_root: Path | str) -> None:
        self.workspace_root = (
            Path(workspace_root)
            .expanduser()
            .resolve()
        )

        self.database_path = (
            self.workspace_root
            / ".doom"
            / self.DATABASE_NAME
        )

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        """Create a configured SQLite connection."""

        connection = sqlite3.connect(self.database_path)

        connection.row_factory = sqlite3.Row

        connection.execute(
            "PRAGMA journal_mode=WAL;"
        )

        connection.execute(
            "PRAGMA foreign_keys=ON;"
        )

        return connection

    def _initialize(self) -> None:
        """Create the database schema if it does not exist."""

        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS files (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    path TEXT NOT NULL UNIQUE,
                    hash TEXT NOT NULL,
                    language TEXT,
                    kind TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    indexed_at TEXT NOT NULL,
                    imports_json TEXT NOT NULL DEFAULT '[]'
                );

                CREATE TABLE IF NOT EXISTS symbols (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_id INTEGER NOT NULL,
                    name TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    line_start INTEGER NOT NULL,
                    line_end INTEGER,
                    parent TEXT,

                    FOREIGN KEY (file_id)
                        REFERENCES files(id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_symbols_name
                ON symbols(name);

                CREATE INDEX IF NOT EXISTS idx_symbols_file
                ON symbols(file_id);
                """
            )

    def get_file_hash(
        self,
        relative_path: Path | str,
    ) -> str | None:
        """Return the stored hash for a file."""

        path = str(relative_path)

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT hash
                FROM files
                WHERE path = ?
                """,
                (path,),
            ).fetchone()

        if row is None:
            return None

        return row["hash"]

    def upsert_file(
        self,
        *,
        relative_path: Path | str,
        file_hash: str,
        language: str | None,
        kind: str,
        size_bytes: int,
        indexed_at: str,
        symbol_result: SymbolResult,
    ) -> None:
        """Insert or replace a file and its extracted symbols."""

        path = str(relative_path)

        imports_json = json.dumps(
            symbol_result.imports,
            ensure_ascii=False,
        )

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO files (
                    path,
                    hash,
                    language,
                    kind,
                    size_bytes,
                    indexed_at,
                    imports_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)

                ON CONFLICT(path)
                DO UPDATE SET
                    hash = excluded.hash,
                    language = excluded.language,
                    kind = excluded.kind,
                    size_bytes = excluded.size_bytes,
                    indexed_at = excluded.indexed_at,
                    imports_json = excluded.imports_json
                """,
                (
                    path,
                    file_hash,
                    language,
                    kind,
                    size_bytes,
                    indexed_at,
                    imports_json,
                ),
            )

            row = connection.execute(
                """
                SELECT id
                FROM files
                WHERE path = ?
                """,
                (path,),
            ).fetchone()

            if row is None:
                raise RuntimeError(
                    f"Failed to retrieve indexed file: {path}"
                )

            file_id = row["id"]

            connection.execute(
                """
                DELETE FROM symbols
                WHERE file_id = ?
                """,
                (file_id,),
            )

            connection.executemany(
                """
                INSERT INTO symbols (
                    file_id,
                    name,
                    kind,
                    line_start,
                    line_end,
                    parent
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        file_id,
                        symbol.name,
                        symbol.kind,
                        symbol.line_start,
                        symbol.line_end,
                        symbol.parent,
                    )
                    for symbol in symbol_result.symbols
                ],
            )

    def remove_file(
        self,
        relative_path: Path | str,
    ) -> None:
        """Remove a file and its symbols from the index."""

        with self._connect() as connection:
            connection.execute(
                """
                DELETE FROM files
                WHERE path = ?
                """,
                (str(relative_path),),
            )

    def list_indexed_files(self) -> set[str]:
        """Return all paths currently stored in the index."""

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT path
                FROM files
                """
            ).fetchall()

        return {
            row["path"]
            for row in rows
        }

    def search_symbols(
        self,
        name: str,
    ) -> list[dict]:
        """Search indexed symbols by name."""

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    files.path,
                    symbols.name,
                    symbols.kind,
                    symbols.line_start,
                    symbols.line_end,
                    symbols.parent
                FROM symbols
                JOIN files
                    ON files.id = symbols.file_id
                WHERE symbols.name LIKE ?
                ORDER BY symbols.name
                """,
                (f"%{name}%",),
            ).fetchall()

        return [
            dict(row)
            for row in rows
        ]