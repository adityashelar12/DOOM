from pathlib import Path

from workspace.manager import WorkspaceManager
from workspace.models import ProjectConfig
from workspace.registry import RegistryManager


def main():
    project_root = Path.cwd()

    print("=" * 50)
    print("DOOM Phase 2 Integration Test")
    print("=" * 50)

    manager = WorkspaceManager(project_root)

    config = ProjectConfig(
        project_name="DOOM",
    )

    print("\nInitializing workspace...")
    manager.initialize(config)

    print("✓ Workspace initialized")

    print("\nLoading configuration...")
    loaded = manager.load_config()

    print(loaded)

    registry = RegistryManager()

    print("\nRegistering project...")
    project = registry.register(
        name=loaded.project_name,
        workspace_path=project_root,
    )

    print(project)

    print("\nRegistered Projects:")

    for item in registry.list_projects():
        print("-", item["name"])

    print("\n✓ Phase 2 PASSED")


if __name__ == "__main__":
    main()