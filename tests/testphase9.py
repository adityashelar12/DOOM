from __future__ import annotations

import shutil
from pathlib import Path

from tools.models import ToolStatus
from tools.registry import ToolRegistry


def main() -> None:
    root = Path.cwd()
    sandbox = root / "sandbox_phase9"

    print("=" * 55)
    print("DOOM Phase 9 — Controlled Tool Layer Test")
    print("=" * 55)

    # Clean leftovers from an interrupted previous test.
    if sandbox.exists():
        shutil.rmtree(sandbox)

    sandbox.mkdir()

    tools = ToolRegistry(root)

    try:
        # --------------------------------------------------
        # TEST 1 — Capabilities
        # --------------------------------------------------

        print("\n[1] Checking tool registry...")

        capabilities = tools.capabilities()

        expected = {
            "filesystem.read",
            "filesystem.create",
            "filesystem.write",
            "filesystem.delete",
            "search.text",
            "patch.replace",
        }

        assert set(capabilities) == expected

        print(f"Capabilities: {len(capabilities)}")
        print("✓ Approved tools registered")

        # --------------------------------------------------
        # TEST 2 — Create
        # --------------------------------------------------

        print("\n[2] Testing safe file creation...")

        target = "sandbox_phase9/example.py"

        original = (
            "def greet():\n"
            '    return "hello"\n'
        )

        result = tools.filesystem.create(
            target,
            original,
        )

        assert result.status == ToolStatus.SUCCESS
        assert (root / target).exists()
        assert result.diff

        print("✓ File created")
        print("✓ Creation diff generated")

        # --------------------------------------------------
        # TEST 3 — Read
        # --------------------------------------------------

        print("\n[3] Testing controlled read...")

        result = tools.filesystem.read(target)

        assert result.status == ToolStatus.SUCCESS
        assert result.content == original

        print("✓ File read successfully")

        # --------------------------------------------------
        # TEST 4 — Write + diff
        # --------------------------------------------------

        print("\n[4] Testing atomic write...")

        updated = (
            "def greet():\n"
            '    return "hello from DOOM"\n'
        )

        result = tools.filesystem.write(
            target,
            updated,
        )

        assert result.status == ToolStatus.SUCCESS
        assert result.diff
        assert "hello from DOOM" in result.diff

        disk_content = (
            root / target
        ).read_text(encoding="utf-8")

        assert disk_content == updated

        print("✓ Atomic write completed")
        print("✓ Unified diff generated")

        # --------------------------------------------------
        # TEST 5 — No-change protection
        # --------------------------------------------------

        print("\n[5] Testing redundant write detection...")

        result = tools.filesystem.write(
            target,
            updated,
        )

        assert result.status == ToolStatus.NO_CHANGE

        print("✓ Redundant write avoided")

        # --------------------------------------------------
        # TEST 6 — Exact patch
        # --------------------------------------------------

        print("\n[6] Testing deterministic patch...")

        result = tools.patch.replace(
            target,
            old='return "hello from DOOM"',
            new='return "phase 9 works"',
        )

        assert result.status == ToolStatus.SUCCESS
        assert result.diff
        assert "phase 9 works" in result.diff

        print("✓ Exact patch applied")
        print("✓ Patch diff generated")

        # --------------------------------------------------
        # TEST 7 — Stale patch protection
        # --------------------------------------------------

        print("\n[7] Testing stale-context protection...")

        result = tools.patch.replace(
            target,
            old='return "hello from DOOM"',
            new='return "this should never happen"',
        )

        assert result.status == ToolStatus.FAILED

        current = (
            root / target
        ).read_text(encoding="utf-8")

        assert "this should never happen" not in current

        print("✓ Stale patch rejected")
        print("✓ Existing source preserved")

        # --------------------------------------------------
        # TEST 8 — Repository search
        # --------------------------------------------------

        print("\n[8] Testing deterministic search...")

        matches = tools.search.search(
            "phase 9 works",
            limit=20,
        )

        assert any(
            match.path == target
            for match in matches
        )

        matching = next(
            match
            for match in matches
            if match.path == target
        )

        print(
            f"Found: {matching.path}:"
            f"{matching.line}:"
            f"{matching.column}"
        )

        print("✓ Repository text search working")

        # --------------------------------------------------
        # TEST 9 — Workspace escape protection
        # --------------------------------------------------

        print("\n[9] Testing workspace containment...")

        result = tools.filesystem.create(
            "../doom_phase9_escape.txt",
            "DO NOT CREATE",
        )

        assert result.status == ToolStatus.DENIED

        assert not (
            root.parent
            / "doom_phase9_escape.txt"
        ).exists()

        print("✓ Workspace escape denied")

        # --------------------------------------------------
        # TEST 10 — Protected DOOM state
        # --------------------------------------------------

        print("\n[10] Testing protected paths...")

        result = tools.filesystem.write(
            ".doom/index.db",
            "destroy",
        )

        assert result.status == ToolStatus.DENIED

        result = tools.filesystem.create(
            ".venv/doom_test.txt",
            "forbidden",
        )

        assert result.status == ToolStatus.DENIED

        print("✓ .doom protected")
        print("✓ .venv protected")

        # --------------------------------------------------
        # TEST 11 — Delete without confirmation
        # --------------------------------------------------

        print("\n[11] Testing deletion confirmation...")

        result = tools.filesystem.delete(
            target
        )

        assert result.status == ToolStatus.DENIED
        assert (root / target).exists()

        print("✓ Unconfirmed deletion denied")

        # --------------------------------------------------
        # TEST 12 — Confirmed deletion
        # --------------------------------------------------

        print("\n[12] Testing confirmed deletion...")

        result = tools.filesystem.delete(
            target,
            confirmed=True,
        )

        assert result.status == ToolStatus.SUCCESS
        assert result.diff
        assert not (root / target).exists()

        print("✓ Confirmed deletion succeeded")
        print("✓ Deletion diff generated")

        # --------------------------------------------------
        # TEST 13 — Missing file handling
        # --------------------------------------------------

        print("\n[13] Testing missing file handling...")

        result = tools.filesystem.read(
            "sandbox_phase9/does_not_exist.py"
        )

        assert result.status == ToolStatus.FAILED

        print("✓ Missing file handled safely")

        print("\n" + "=" * 55)
        print("✓ PHASE 9 PASSED")
        print("=" * 55)

    finally:
        # The test must not leave disposable project files behind.
        if sandbox.exists():
            shutil.rmtree(sandbox)


if __name__ == "__main__":
    main()