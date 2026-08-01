from __future__ import annotations

import hashlib
from pathlib import Path


class FileHasher:
    """Produces deterministic content hashes for repository files."""

    DEFAULT_CHUNK_SIZE = 64 * 1024  # 64 KB

    @classmethod
    def hash_file(
        cls,
        path: Path | str,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
    ) -> str:
        """
        Return the SHA-256 hash of a file.

        The file is read incrementally so large files are not loaded
        entirely into memory.
        """

        file_path = Path(path)

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Cannot hash missing file: {file_path}"
            )

        if chunk_size <= 0:
            raise ValueError(
                "chunk_size must be greater than zero."
            )

        digest = hashlib.sha256()

        with file_path.open("rb") as file:
            while chunk := file.read(chunk_size):
                digest.update(chunk)

        return digest.hexdigest()