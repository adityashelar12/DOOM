from pathlib import Path

from knowledge.builder import KnowledgeGraphBuilder
from knowledge.database import KnowledgeDatabase
from knowledge.graph import KnowledgeGraph
from knowledge.models import EdgeType


def main() -> None:
    root = Path.cwd()

    print("=" * 50)
    print("DOOM Phase 5 — Knowledge Graph Test")
    print("=" * 50)

    # --------------------------------------------------
    # TEST 1 — Build graph
    # --------------------------------------------------

    print("\n[1] Building knowledge graph...")

    builder = KnowledgeGraphBuilder(root)
    snapshot = builder.build()

    print(f"Nodes : {len(snapshot.nodes)}")
    print(f"Edges : {len(snapshot.edges)}")

    assert len(snapshot.nodes) > 0
    assert len(snapshot.edges) > 0

    print("✓ Knowledge graph built")

    # --------------------------------------------------
    # TEST 2 — Persistent database
    # --------------------------------------------------

    print("\n[2] Checking persistent graph database...")

    database_path = root / ".doom" / "knowledge.db"

    assert database_path.exists()
    assert database_path.is_file()

    print(f"Database: {database_path}")
    print("✓ knowledge.db exists")

    # --------------------------------------------------
    # TEST 3 — Search
    # --------------------------------------------------

    print("\n[3] Searching for RepositoryIndexer...")

    database = KnowledgeDatabase(root)
    graph = KnowledgeGraph(database)

    results = graph.search("RepositoryIndexer")

    assert results

    for node in results:
        print(
            f"{node.type.value}: "
            f"{node.name} "
            f"→ {node.file_path}"
        )

    print("✓ Symbol search working")

    # --------------------------------------------------
    # TEST 4 — Deterministic ID
    # --------------------------------------------------

    print("\n[4] Checking deterministic node ID...")

    indexer_nodes = [
        node
        for node in results
        if node.name == "RepositoryIndexer"
    ]

    assert indexer_nodes

    indexer_node = indexer_nodes[0]

    expected_id = (
        "symbol:repository/indexer.py:"
        "RepositoryIndexer"
    )

    assert indexer_node.id == expected_id

    print(f"ID: {indexer_node.id}")
    print("✓ Deterministic IDs working")

    # --------------------------------------------------
    # TEST 5 — File contains symbol
    # --------------------------------------------------

    print("\n[5] Checking CONTAINS relationship...")

    file_id = "file:repository/indexer.py"

    contained = graph.neighbors(
        file_id,
        edge_type=EdgeType.CONTAINS,
    )

    assert any(
        node.name == "RepositoryIndexer"
        for node in contained
    )

    print(
        f"repository/indexer.py contains "
        f"{len(contained)} symbols"
    )

    print("✓ CONTAINS relationships working")

    # --------------------------------------------------
    # TEST 6 — Internal imports
    # --------------------------------------------------

    print("\n[6] Checking internal import resolution...")

    imports = graph.neighbors(
        file_id,
        edge_type=EdgeType.IMPORTS,
    )

    for node in imports:
        print(f"IMPORTS → {node.file_path}")

    assert any(
        node.file_path == "repository/scanner.py"
        for node in imports
    )

    assert any(
        node.file_path == "repository/database.py"
        for node in imports
    )

    print("✓ Internal imports resolved")

    # --------------------------------------------------
    # TEST 7 — Graph traversal
    # --------------------------------------------------

    print("\n[7] Traversing dependency neighborhood...")

    traversal = graph.traverse(
        file_id,
        max_depth=2,
        edge_types={
            EdgeType.IMPORTS,
            EdgeType.CONTAINS,
        },
    )

    print(f"Traversal nodes : {len(traversal.nodes)}")
    print(f"Traversal edges : {len(traversal.edges)}")

    assert len(traversal.nodes) > 1
    assert len(traversal.edges) > 0

    print("✓ Bounded graph traversal working")

    # --------------------------------------------------
    # TEST 8 — Rebuild stability
    # --------------------------------------------------

    print("\n[8] Rebuilding graph...")

    second_snapshot = builder.build()

    first_ids = {
        node.id
        for node in snapshot.nodes
    }

    second_ids = {
        node.id
        for node in second_snapshot.nodes
    }

    assert first_ids == second_ids

    print("✓ Graph rebuild preserves node identities")

    print("\n" + "=" * 50)
    print("✓ PHASE 5 PASSED")
    print("=" * 50)


if __name__ == "__main__":
    main()