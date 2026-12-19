# DOOM — Differentiating Orchestration Operational Method

**DOOM** is a modular, local-first AI coding and engineering agent built for deterministic orchestration, policy-gated tool execution, token-budgeted context assembly, and persistent workspace state. It runs local models via **Ollama** (`qwen3:latest` by default) and reserves configuration slots for pluggable **cloud LLM API providers** alongside local inference.

Ships with an 8-command **CLI** and a local **Server-Sent Events (SSE) web UI**.

## Why DOOM

Most coding agents wrap a single prompt loop around raw shell calls. DOOM separates planning, context selection, policy enforcement, execution, validation, and recovery into explicit subsystems so failures are diagnosable, runs remain auditable, and workspace state persists across sessions.

## CLI Commands

Run via `python -m doom [--workspace PATH] <command>`:

| Command | Purpose |
| :--- | :--- |
| `init` | Create the DOOM workspace configuration |
| `index` | Index the repository and build the knowledge graph |
| `context` | Show the context DOOM would send the model for an objective |
| `plan` | Produce a plan without executing it |
| `run` | Plan, execute, validate, and record one objective |
| `serve` | Run the local DOOM app |
| `session` | Show the current engineering session |
| `report` | Print the full session report |

## Architecture

| Subsystem | Responsibility |
| :--- | :--- |
| `doom.py` | CLI entry point and subcommand orchestration |
| `planner/` | LLM-backed plan generation (`OllamaLLMClient`), parsing, normalization, and validation |
| `orchestrator/` | Multi-step execution coordination, state tracking, and reporting |
| `executor/` | Normalized action execution, command runner, and policy gating |
| `validator/` | Post-action validation, snapshots, failure diagnosis, and recovery |
| `context/` | Token-budgeted file selection, formatting, and prompt assembly |
| `repository/` | Workspace scanning, content hashing, symbol extraction, and SQLite indexing |
| `knowledge/` | Knowledge graph construction, entity resolution, and persistent storage |
| `memory/` | Long-term project memory (`dna.py`), retrieval, and persistence |
| `session/` | Session lifecycle, run history, and session memory |
| `tools/` | Tool registry, filesystem ops, diffing, patching, search, and tool policy |
| `events/` | Structured run event bus backing CLI logs and live UI streaming |
| `runtime/` | Runtime lifecycle and execution state models |
| `workspace/` | Workspace initialization, config, and registry |
| `server/` | Local HTTP app, job handler, SSE broadcaster, and `web/` frontend |
| `llm/` & `parsing/` | Model provider interface and structured JSON text parsing |
| `tests/` | Phase verification suite (`testphase2.py` – `testphase15.py`) |

## Model Support

* **Local Inference (Active Default):** Ollama (`ollama==0.6.2`) running `qwen3:latest` (default model in `doom.py`, `planner/llm.py`, and `workspace/models.py`)
* **Cloud LLM API Keys (Planned / Extensible):** `.env.example` reserves slots for OpenAI, Anthropic, and Gemini keys to wire into the `llm/` provider interface for hybrid local + cloud orchestration

## Tech Stack

* **Core:** Python 3.11, Pydantic 2.13, AnyIO 4.12, HTTPX 0.28, UUID6
* **CLI & UI:** Typer 0.23, Rich 15, local HTTP/SSE web frontend (`server/web/`)
* **Local Persistence:** SQLite runtime databases under `.doom/` (`index.db`, `knowledge.db`, `memory.db`, excluded via `.gitignore`)

## Quickstart

### 1. Pull the default local model
```bash
ollama pull qwen3:latest