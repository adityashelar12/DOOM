from __future__ import annotations

from http.server import ThreadingHTTPServer
from pathlib import Path

from server.handler import DoomRequestHandler
from server.jobs import JobManager


class DoomServer(ThreadingHTTPServer):
    """
    Threaded local server for the DOOM app.

    Threading is required rather than incidental: an SSE
    connection is held open for the whole run, so a single
    threaded server would block every other request behind it.
    """

    daemon_threads = True
    allow_reuse_address = True


def build_server(
    root: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
) -> DoomServer:

    jobs = JobManager(root)

    handler = type(
        "BoundDoomRequestHandler",
        (DoomRequestHandler,),
        {
            "root": root,
            "jobs": jobs,
        },
    )

    return DoomServer(
        (host, port),
        handler,
    )


def serve(
    root: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
) -> None:

    server = build_server(
        root,
        host=host,
        port=port,
    )

    print(
        f"DOOM is running at http://{host}:{port}\n"
        f"Workspace: {root}\n"
        f"Press Ctrl+C to stop."
    )

    try:
        server.serve_forever()

    except KeyboardInterrupt:
        print("\nStopping.")

    finally:
        server.server_close()
