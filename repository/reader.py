from __future__ import annotations

from pathlib import Path


class FileReader:
    """Safely reads text files for repository indexing."""

    DEFAULT_MAX_BYTES = 2 * 1024 * 1024  # 2 MB

    def __init__(
        self,
        max_bytes: int = DEFAULT_MAX_BYTES,
    ) -> None:
        if max_bytes <= 0:
            raise ValueError(
                "max_bytes must be greater than zero."
            )

        self.max_bytes = max_bytes

    def read(self, path: Path | str) -> str:
        """
        Read a text file safely.

        UTF-8 is preferred. Invalid byte sequences are replaced instead
        of crashing the indexing process.
        """

        file_path = Path(path)

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Cannot read missing file: {file_path}"
            )

        size = file_path.stat().st_size

        if size > self.max_bytes:
            raise ValueError(
                f"File exceeds indexing limit "
                f"({size:,} > {self.max_bytes:,} bytes): "
                f"{file_path}"
            )

        with file_path.open(
            "r",
            encoding="utf-8",
            errors="replace",
        ) as file:
            return file.read()