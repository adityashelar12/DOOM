from __future__ import annotations

import json
import queue
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from context.assembler import ContextAssembler
from knowledge.builder import KnowledgeGraphBuilder
from repository.indexer import RepositoryIndexer
from session.session import SessionEngine
from workspace.config import ConfigManager

WEB_ROOT = (
    Path(__file__).parent
    / "web"
)

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
}

OLLAMA_URL = "http://localhost:11434"

# Heartbeat cadence for an idle SSE stream. Without traffic a
# proxy or the browser may drop a quiet connection.
SSE_HEARTBEAT_SECONDS = 15.0


class DoomRequestHandler(BaseHTTPRequestHandler):
    """
    Routes HTTP for the local DOOM app.

    Presentation and transport only. Every request delegates to
    an existing engine component; nothing here plans, executes
    or persists.

    The server binds to loopback and is single-user, so there is
    no authentication. That assumption must be revisited before
    this ever listens on a non-local interface.
    """

    server_version = "DOOM"

    # Bound by the server factory.
    root: Path
    jobs: Any

    # --------------------------------------------------
    # Response helpers
    # --------------------------------------------------

    def _send_json(
        self,
        payload: Any,
        status: int = 200,
    ) -> None:

        body = json.dumps(
            payload,
            default=str,
        ).encode("utf-8")

        self.send_response(status)
        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8",
        )
        self.send_header(
            "Content-Length",
            str(len(body)),
        )
        self.end_headers()

        self.wfile.write(body)

    def _send_error_json(
        self,
        message: str,
        status: int = 400,
    ) -> None:

        self._send_json(
            {"error": message},
            status,
        )

    def _read_json(self) -> dict[str, Any]:

        length = int(
            self.headers.get(
                "Content-Length",
                0,
            )
        )

        if not length:
            return {}

        raw = self.rfile.read(length)

        try:
            data = json.loads(raw)

        except json.JSONDecodeError:
            return {}

        return data if isinstance(data, dict) else {}

    def log_message(
        self,
        format: str,
        *args: Any,
    ) -> None:
        # Default logging writes a line per asset request and
        # buries the messages that matter.
        return None

    # --------------------------------------------------
    # Routing
    # --------------------------------------------------

    def do_GET(self) -> None:

        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        try:

            if path in ("/", "/index.html"):
                return self._serve_static("index.html")

            if path.startswith("/static/"):
                return self._serve_static(
                    path[len("/static/"):]
                )

            if path == "/api/health":
                return self._send_json(
                    {"status": "ok"}
                )

            if path == "/api/models":
                return self._api_models()

            if path == "/api/settings":
                return self._api_get_settings()

            if path == "/api/session":
                return self._api_session()

            if path == "/api/context":
                return self._api_context(query)

            if path == "/api/jobs":
                return self._send_json(
                    self.jobs.recent()
                )

            if path.startswith("/api/jobs/"):
                return self._api_job(
                    path.rsplit("/", 1)[-1]
                )

            if path.startswith("/api/events/"):
                return self._api_events(
                    path.rsplit("/", 1)[-1]
                )

            self._send_error_json(
                "Not found",
                404,
            )

        except Exception as exc:
            self._send_error_json(
                f"{type(exc).__name__}: {exc}",
                500,
            )

    def do_POST(self) -> None:

        path = urlparse(self.path).path

        try:

            if path == "/api/run":
                return self._api_run()

            if path == "/api/index":
                return self._api_index()

            self._send_error_json(
                "Not found",
                404,
            )

        except Exception as exc:
            self._send_error_json(
                f"{type(exc).__name__}: {exc}",
                500,
            )

    def do_PUT(self) -> None:

        path = urlparse(self.path).path

        try:

            if path == "/api/settings":
                return self._api_put_settings()

            self._send_error_json(
                "Not found",
                404,
            )

        except Exception as exc:
            self._send_error_json(
                f"{type(exc).__name__}: {exc}",
                500,
            )

    # --------------------------------------------------
    # Static assets
    # --------------------------------------------------

    def _serve_static(
        self,
        relative: str,
    ) -> None:

        target = (
            WEB_ROOT / relative
        ).resolve()

        # Containment check. Without it a crafted path could
        # read files outside the asset directory.
        try:
            target.relative_to(
                WEB_ROOT.resolve()
            )
        except ValueError:
            return self._send_error_json(
                "Forbidden",
                403,
            )

        if not target.is_file():
            return self._send_error_json(
                "Not found",
                404,
            )

        body = target.read_bytes()

        self.send_response(200)
        self.send_header(
            "Content-Type",
            CONTENT_TYPES.get(
                target.suffix,
                "application/octet-stream",
            ),
        )
        self.send_header(
            "Content-Length",
            str(len(body)),
        )
        self.end_headers()

        self.wfile.write(body)

    # --------------------------------------------------
    # Server-sent events
    # --------------------------------------------------

    def _api_events(
        self,
        job_id: str,
    ) -> None:

        job = self.jobs.get(job_id)

        if job is None:
            return self._send_error_json(
                "Unknown job",
                404,
            )

        subscriber = job.broadcast.subscribe()

        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/event-stream; charset=utf-8",
        )
        self.send_header(
            "Cache-Control",
            "no-cache",
        )
        self.end_headers()

        try:
            while True:

                try:
                    event = subscriber.get(
                        timeout=SSE_HEARTBEAT_SECONDS
                    )

                except queue.Empty:
                    self._write_sse_comment()
                    continue

                if event is None:
                    self._write_sse(
                        "done",
                        job.summary(),
                    )
                    break

                self._write_sse(
                    "run",
                    event.model_dump(
                        mode="json"
                    ),
                )

        except (
            BrokenPipeError,
            ConnectionResetError,
        ):
            # Browser navigated away mid-run. Not an error.
            pass

        finally:
            job.broadcast.unsubscribe(
                subscriber
            )

    def _write_sse(
        self,
        name: str,
        payload: Any,
    ) -> None:

        body = json.dumps(
            payload,
            default=str,
        )

        self.wfile.write(
            f"event: {name}\ndata: {body}\n\n".encode(
                "utf-8"
            )
        )

        self.wfile.flush()

    def _write_sse_comment(self) -> None:

        self.wfile.write(b": keep-alive\n\n")
        self.wfile.flush()

    # --------------------------------------------------
    # API — engine
    # --------------------------------------------------

    def _api_run(self) -> None:

        data = self._read_json()

        objective = str(
            data.get("objective", "")
        ).strip()

        if not objective:
            return self._send_error_json(
                "An objective is required."
            )

        confirm = data.get("confirm") or []

        job = self.jobs.start_run(
            objective,
            model=str(
                data.get("model")
                or "qwen3:latest"
            ),
            context_tokens=int(
                data.get("context_tokens")
                or 12_000
            ),
            confirmed_steps=(
                {int(step) for step in confirm}
                if confirm
                else None
            ),
        )

        self._send_json(
            {"job_id": job.job_id},
            202,
        )

    def _api_index(self) -> None:

        result = RepositoryIndexer(
            self.root
        ).index()

        snapshot = KnowledgeGraphBuilder(
            self.root
        ).build()

        self._send_json(
            {
                "scanned": result.scanned,
                "indexed": result.indexed,
                "skipped": result.skipped,
                "removed": result.removed,
                "failed": result.failed,
                "nodes": len(snapshot.nodes),
                "edges": len(snapshot.edges),
            }
        )

    def _api_context(
        self,
        query: dict[str, list[str]],
    ) -> None:

        objective = (
            query.get("objective", [""])[0]
        ).strip()

        if not objective:
            return self._send_error_json(
                "An objective is required."
            )

        budget = int(
            query.get(
                "context_tokens",
                ["12000"],
            )[0]
        )

        package = ContextAssembler(
            self.root,
            max_tokens=budget,
        ).assemble(objective)

        self._send_json(
            {
                "budget": budget,
                "estimated_tokens": (
                    package.estimated_tokens
                ),
                "items": [
                    {
                        "type": item.type.value,
                        "source": item.source,
                        "tokens": (
                            item.estimated_tokens
                        ),
                    }
                    for item in package.items
                ],
            }
        )

    def _api_job(
        self,
        job_id: str,
    ) -> None:

        job = self.jobs.get(job_id)

        if job is None:
            return self._send_error_json(
                "Unknown job",
                404,
            )

        self._send_json(
            job.summary()
        )

    def _api_session(self) -> None:

        engine = SessionEngine(
            self.root,
            orchestrator=None,
        )

        self._send_json(
            {
                "session_id": engine.session_id,
                "status": engine.status.value,
                "total_runs": engine.total_runs,
                "successful_runs": (
                    engine.successful_runs
                ),
                "failed_runs": engine.failed_runs,
                "modified_files": (
                    engine.modified_files
                ),
                "completed_objectives": (
                    engine.completed_objectives
                ),
                "outstanding_todos": [
                    todo.description
                    for todo in engine.outstanding_todos
                ],
            }
        )

    # --------------------------------------------------
    # API — settings and models
    # --------------------------------------------------

    def _api_get_settings(self) -> None:

        manager = ConfigManager(self.root)

        if not manager.exists():
            return self._send_error_json(
                "Workspace not initialized. Run 'doom init'.",
                404,
            )

        self._send_json(
            manager.load().model_dump(
                mode="json"
            )
        )

    def _api_put_settings(self) -> None:

        manager = ConfigManager(self.root)

        if not manager.exists():
            return self._send_error_json(
                "Workspace not initialized. Run 'doom init'.",
                404,
            )

        data = self._read_json()

        allowed = {
            key: value
            for key, value in data.items()
            if key
            in {
                "project_name",
                "model_provider",
                "default_model",
                "context_tokens",
            }
        }

        if not allowed:
            return self._send_error_json(
                "No writable settings supplied."
            )

        try:
            updated = manager.update(**allowed)

        except ValueError as exc:
            return self._send_error_json(
                str(exc)
            )

        self._send_json(
            updated.model_dump(mode="json")
        )

    def _api_models(self) -> None:
        """
        List local models with their real context ceiling.

        The ceiling is read per model rather than assumed. A
        settings slider that promised more than the model can
        hold would silently truncate context instead of
        failing.
        """

        try:
            tags = self._ollama_json(
                "/api/tags"
            )

        except OSError as exc:
            return self._send_json(
                {
                    "models": [],
                    "error": (
                        f"Ollama unreachable: {exc}"
                    ),
                }
            )

        models: list[dict[str, Any]] = []

        for entry in tags.get("models", []):

            name = entry.get("name")

            if not name:
                continue

            models.append(
                {
                    "name": name,
                    "size": entry.get("size"),
                    "context_length": (
                        self._context_length(name)
                    ),
                }
            )

        self._send_json(
            {"models": models}
        )

    def _context_length(
        self,
        name: str,
    ) -> int | None:

        try:
            detail = self._ollama_json(
                "/api/show",
                {"model": name},
            )

        except OSError:
            return None

        info = detail.get(
            "model_info",
            {},
        )

        for key, value in info.items():
            if key.endswith("context_length"):
                return int(value)

        return None

    @staticmethod
    def _ollama_json(
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:

        request = urllib.request.Request(
            f"{OLLAMA_URL}{path}",
            data=(
                json.dumps(payload).encode("utf-8")
                if payload is not None
                else None
            ),
            headers={
                "Content-Type": "application/json",
            },
        )

        with urllib.request.urlopen(
            request,
            timeout=10,
        ) as response:
            return json.loads(
                response.read()
            )
