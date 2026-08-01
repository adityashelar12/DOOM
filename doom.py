"""
DOOM command line interface.

The CLI owns argument parsing and presentation only. Every
command wires existing components together and delegates. No
planning, execution, validation or persistence logic lives
here, so the engine stays usable without it.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from context.assembler import ContextAssembler
from executor.executor import Executor
from knowledge.builder import KnowledgeGraphBuilder
from orchestrator.orchestrator import Orchestrator
from orchestrator.report import RunReportFormatter
from planner.llm import LLMError, OllamaLLMClient
from planner.parser import PlanParseError
from planner.planner import Planner
from planner.validator import PlanValidationError
from repository.indexer import RepositoryIndexer
from runtime.runtime import AgentRuntime
from session.report import SessionReport
from session.session import SessionEngine
from validator.recovery import RecoveryEngine
from validator.validator import ValidationEngine
from workspace.manager import WorkspaceManager
from workspace.models import ProjectConfig

DEFAULT_MODEL = "qwen3:latest"

# Emitted whenever a command needs an index that is missing.
NO_INDEX_HINT = (
    "No knowledge graph found. Run 'doom index' first, "
    "otherwise DOOM plans without repository context."
)


# ==========================================================
# Composition
# ==========================================================

def build_orchestrator(
    root: Path,
    *,
    model: str,
    context_tokens: int,
) -> Orchestrator:
    """
    Assemble the real component graph.

    A single client is shared by planner, executor and recovery
    today. Routing different stages to different models is a
    change to this function alone.
    """

    llm = OllamaLLMClient(
        model=model
    )

    return Orchestrator(
        root,
        planner=Planner(
            root,
            llm=llm,
            context_tokens=context_tokens,
        ),
        executor=Executor(
            root,
            llm=llm,
        ),
        validator=ValidationEngine(
            root
        ),
        recovery=RecoveryEngine(
            root,
            llm=llm,
            max_repair_attempts=3,
        ),
    )


def has_context(
    root: Path,
) -> bool:
    """Report whether a knowledge graph has been built."""

    return (
        root
        / ".doom"
        / "knowledge.db"
    ).is_file()


# ==========================================================
# Commands
# ==========================================================

def command_init(
    root: Path,
    arguments: argparse.Namespace,
) -> int:

    manager = WorkspaceManager(root)

    if manager.exists() and not arguments.force:
        print(
            f"Workspace already initialized at {root}.\n"
            f"Use --force to overwrite the configuration."
        )
        return 1

    manager.initialize(
        ProjectConfig(
            project_name=(
                arguments.name
                or root.name
            ),
            default_model=arguments.model,
        )
    )

    print(f"Initialized DOOM workspace at {root}")
    print("Next: doom index")

    return 0


def command_index(
    root: Path,
    arguments: argparse.Namespace,
) -> int:

    print(f"Indexing {root} ...")

    result = RepositoryIndexer(
        root
    ).index()

    print(
        f"  scanned {result.scanned}, "
        f"indexed {result.indexed}, "
        f"skipped {result.skipped}, "
        f"removed {result.removed}, "
        f"failed {result.failed}"
    )

    print("Building knowledge graph ...")

    snapshot = KnowledgeGraphBuilder(
        root
    ).build()

    print(
        f"  {len(snapshot.nodes)} nodes, "
        f"{len(snapshot.edges)} edges"
    )

    print("\nIndex complete.")

    return 0


def command_context(
    root: Path,
    arguments: argparse.Namespace,
) -> int:
    """Show what DOOM would send the model for an objective."""

    if not has_context(root):
        print(NO_INDEX_HINT)
        return 1

    package = ContextAssembler(
        root,
        max_tokens=arguments.context_tokens,
    ).assemble(
        arguments.objective
    )

    print(
        f"Objective : {arguments.objective}\n"
        f"Budget    : {arguments.context_tokens} tokens\n"
        f"Selected  : {package.estimated_tokens} tokens "
        f"across {len(package.items)} items\n"
    )

    if not package.items:
        print(NO_INDEX_HINT)
        return 1

    for item in package.items:
        print(
            f"  {item.type.value:12} "
            f"{item.source}"
        )

    return 0


def command_plan(
    root: Path,
    arguments: argparse.Namespace,
) -> int:
    """Plan only. Nothing is written to the repository."""

    if not has_context(root):
        print(f"{NO_INDEX_HINT}\n")

    planner = Planner(
        root,
        llm=OllamaLLMClient(
            model=arguments.model
        ),
        context_tokens=arguments.context_tokens,
    )

    result = planner.plan(
        arguments.objective
    )

    plan = result.plan

    print(
        f"\nModel     : {result.model}\n"
        f"Context   : {result.context_tokens} tokens\n"
        f"Objective : {plan.objective}\n"
        f"Summary   : {plan.summary}\n"
    )

    print("Plan:")

    for step in plan.steps:

        targets = (
            ", ".join(step.targets)
            if step.targets
            else "-"
        )

        depends = (
            ", ".join(
                str(dependency)
                for dependency in step.depends_on
            )
            if step.depends_on
            else "-"
        )

        print(
            f"\n  {step.id}. "
            f"{step.action.value.upper()}"
            f"  [risk: {step.risk.value}]"
        )

        print(f"     {step.description}")
        print(f"     targets    : {targets}")
        print(f"     depends on : {depends}")

        if step.requires_confirmation:
            print("     requires confirmation")

    if plan.assumptions:
        print("\nAssumptions:")
        for assumption in plan.assumptions:
            print(f"  - {assumption}")

    if plan.risks:
        print("\nRisks:")
        for risk in plan.risks:
            print(f"  - {risk}")

    print(
        "\nPlan only. Nothing was modified. "
        "Use 'doom run' to execute."
    )

    return 0


def command_run(
    root: Path,
    arguments: argparse.Namespace,
) -> int:

    if not has_context(root):
        print(f"{NO_INDEX_HINT}\n")

    runtime = AgentRuntime(
        root,
        orchestrator=build_orchestrator(
            root,
            model=arguments.model,
            context_tokens=arguments.context_tokens,
        ),
    )

    runtime.start()

    try:
        result = runtime.run(
            arguments.objective,
            confirmed_steps=(
                set(arguments.confirm)
                if arguments.confirm
                else None
            ),
        )

    finally:
        runtime.stop()

    print(
        RunReportFormatter.format(
            result
        )
    )

    return 0 if result.success else 1


def command_serve(
    root: Path,
    arguments: argparse.Namespace,
) -> int:
    """Serve the local DOOM app."""

    # Imported here so the CLI keeps working even if the server
    # package is unavailable, and so no server code loads for
    # plain command line use.
    from server.app import serve

    if not has_context(root):
        print(f"{NO_INDEX_HINT}\n")

    serve(
        root,
        host=arguments.host,
        port=arguments.port,
    )

    return 0


def command_session(
    root: Path,
    arguments: argparse.Namespace,
) -> int:

    engine = SessionEngine(
        root,
        orchestrator=None,
    )

    print(
        f"Session   : {engine.session_id}\n"
        f"Status    : {engine.status.value}\n"
        f"Runs      : {engine.total_runs} "
        f"({engine.successful_runs} succeeded, "
        f"{engine.failed_runs} failed)"
    )

    outstanding = engine.outstanding_todos

    if outstanding:
        print("\nOutstanding TODOs:")
        for todo in outstanding:
            print(f"  - {todo.description}")

    modified = engine.modified_files

    if modified:
        print("\nModified files:")
        for path in modified:
            print(f"  - {path}")

    if not outstanding and not modified:
        print("\nNo recorded engineering work yet.")

    return 0


def command_report(
    root: Path,
    arguments: argparse.Namespace,
) -> int:

    engine = SessionEngine(
        root,
        orchestrator=None,
    )

    print(
        SessionReport(
            engine.session
        ).text()
    )

    return 0


# ==========================================================
# Argument parsing
# ==========================================================

def build_parser() -> argparse.ArgumentParser:

    parser = argparse.ArgumentParser(
        prog="doom",
        description=(
            "DOOM — deterministic orchestrated "
            "operations machine."
        ),
    )

    parser.add_argument(
        "--workspace",
        default=".",
        help="Workspace root (default: current directory).",
    )

    commands = parser.add_subparsers(
        dest="command",
        required=True,
    )

    # ----- init -----
    initializer = commands.add_parser(
        "init",
        help="Create the DOOM workspace configuration.",
    )

    initializer.add_argument(
        "--name",
        default=None,
        help="Project name (default: directory name).",
    )

    initializer.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"Default model (default: {DEFAULT_MODEL}).",
    )

    initializer.add_argument(
        "--force",
        action="store_true",
        help="Overwrite an existing configuration.",
    )

    initializer.set_defaults(
        handler=command_init
    )

    # ----- index -----
    indexer = commands.add_parser(
        "index",
        help=(
            "Index the repository and build the "
            "knowledge graph."
        ),
    )

    indexer.set_defaults(
        handler=command_index
    )

    # ----- context -----
    context = commands.add_parser(
        "context",
        help=(
            "Show the context DOOM would send the "
            "model for an objective."
        ),
    )

    context.add_argument("objective")

    context.add_argument(
        "--context-tokens",
        type=int,
        default=12_000,
    )

    context.set_defaults(
        handler=command_context
    )

    # ----- plan -----
    planner = commands.add_parser(
        "plan",
        help="Produce a plan without executing it.",
    )

    planner.add_argument("objective")

    planner.add_argument(
        "--model",
        default=DEFAULT_MODEL,
    )

    planner.add_argument(
        "--context-tokens",
        type=int,
        default=12_000,
    )

    planner.set_defaults(
        handler=command_plan
    )

    # ----- run -----
    runner = commands.add_parser(
        "run",
        help=(
            "Plan, execute, validate and record "
            "one objective."
        ),
    )

    runner.add_argument("objective")

    runner.add_argument(
        "--model",
        default=DEFAULT_MODEL,
    )

    runner.add_argument(
        "--context-tokens",
        type=int,
        default=12_000,
    )

    runner.add_argument(
        "--confirm",
        type=int,
        nargs="*",
        default=None,
        metavar="STEP_ID",
        help=(
            "Approve steps that require confirmation, "
            "by step id."
        ),
    )

    runner.set_defaults(
        handler=command_run
    )

    # ----- serve -----
    server = commands.add_parser(
        "serve",
        help="Run the local DOOM app.",
    )

    server.add_argument(
        "--host",
        default="127.0.0.1",
        help=(
            "Bind address (default: 127.0.0.1). "
            "The app has no authentication, so binding "
            "beyond loopback exposes the workspace."
        ),
    )

    server.add_argument(
        "--port",
        type=int,
        default=8765,
    )

    server.set_defaults(
        handler=command_serve
    )

    # ----- session -----
    session = commands.add_parser(
        "session",
        help="Show the current engineering session.",
    )

    session.set_defaults(
        handler=command_session
    )

    # ----- report -----
    report = commands.add_parser(
        "report",
        help="Print the full session report.",
    )

    report.set_defaults(
        handler=command_report
    )

    return parser


# ==========================================================
# Entry point
# ==========================================================

def main(
    argv: list[str] | None = None,
) -> int:

    arguments = build_parser().parse_args(
        argv
    )

    root = (
        Path(arguments.workspace)
        .expanduser()
        .resolve()
    )

    if not root.is_dir():
        print(
            f"Workspace does not exist: {root}",
            file=sys.stderr,
        )
        return 2

    try:
        return arguments.handler(
            root,
            arguments,
        )

    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130

    except (
        LLMError,
        PlanParseError,
        PlanValidationError,
    ) as error:
        # Expected model and plan failures. A traceback adds
        # nothing a user can act on.
        print(
            f"\n{type(error).__name__}: {error}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
