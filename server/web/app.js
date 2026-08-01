"use strict";

// Stage order mirrors RunStateMachine.ALLOWED. RECOVERING is
// omitted from the default rail because it only appears when
// validation fails; it is inserted live if it arrives.
const STAGES = [
  "planning",
  "planned",
  "snapshotted",
  "executing",
  "validating",
  "completed",
];

const $ = (id) => document.getElementById(id);

const state = {
  source: null,
  jobId: null,
  steps: new Map(),
  models: [],
};

// ---------------------------------------------------------
// Utilities
// ---------------------------------------------------------

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[c]);
}

async function api(path, options) {
  const response = await fetch(path, options);
  const text = await response.text();

  let body = null;
  try {
    body = text ? JSON.parse(text) : null;
  } catch {
    throw new Error(text.slice(0, 200));
  }

  if (!response.ok) {
    throw new Error((body && body.error) || response.statusText);
  }
  return body;
}

// ---------------------------------------------------------
// Tabs
// ---------------------------------------------------------

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    tab.classList.add("active");
    $(`view-${tab.dataset.view}`).classList.add("active");

    if (tab.dataset.view === "session") loadSession();
    if (tab.dataset.view === "settings") loadSettings();
  });
});

// ---------------------------------------------------------
// Run
// ---------------------------------------------------------

function renderStages(active, failed) {
  const rail = STAGES.includes(active) || !active
    ? STAGES
    : [...STAGES.slice(0, -1), active, "completed"];

  const reached = rail.indexOf(active);

  $("stages").innerHTML = rail
    .map((stage, index) => {
      let cls = "stage";
      if (failed && stage === active) cls += " failed";
      else if (index < reached) cls += " done";
      else if (index === reached) cls += " current";
      return `<div class="${cls}">${escapeHtml(stage)}</div>`;
    })
    .join("");
}

function renderSteps() {
  $("steps").innerHTML = [...state.steps.values()]
    .map((step) => {
      const status = step.status || "running";
      return `
        <div class="step ${escapeHtml(status)}">
          <div class="step-head">
            <span>${escapeHtml(step.id)}. ${escapeHtml(step.action || "")}</span>
            <span>${escapeHtml(status)}</span>
          </div>
          <div class="step-desc">${escapeHtml(step.description || step.message || "")}</div>
        </div>`;
    })
    .join("");
}

function renderDiff(target, diff) {
  const body = diff
    .split("\n")
    .map((line) => {
      let cls = "";
      if (line.startsWith("+") && !line.startsWith("+++")) cls = "add";
      else if (line.startsWith("-") && !line.startsWith("---")) cls = "del";
      else if (line.startsWith("@@") || line.startsWith("---") || line.startsWith("+++")) cls = "meta";
      return `<span class="${cls}">${escapeHtml(line)}</span>`;
    })
    .join("\n");

  const node = document.createElement("div");
  node.className = "diff";
  node.innerHTML =
    `<div class="diff-file">${escapeHtml(target || "diff")}</div><pre>${body}</pre>`;
  $("diffs").appendChild(node);
}

function log(event) {
  const line = document.createElement("div");
  line.innerHTML =
    `<span class="seq">${String(event.sequence).padStart(3, "0")}</span>` +
    `${escapeHtml(event.kind)} ${escapeHtml(event.message || "")}`;
  $("log").appendChild(line);
  $("log").scrollTop = $("log").scrollHeight;
}

function setStatus(text) {
  const pill = $("run-status");
  pill.textContent = text;
  pill.className = `pill ${text}`;
}

function handleEvent(event) {
  log(event);

  switch (event.kind) {
    case "run_started":
      $("run-objective").textContent = event.message;
      break;

    case "stage_changed":
      renderStages(event.status, event.status === "failed");
      break;

    case "step_started": {
      const id = event.payload.step_id;
      state.steps.set(id, {
        id,
        action: event.payload.action,
        description: event.message,
        status: "running",
      });
      renderSteps();
      break;
    }

    case "step_completed": {
      const id = event.payload.step_id;
      const existing = state.steps.get(id) || { id };
      state.steps.set(id, {
        ...existing,
        action: event.payload.action || existing.action,
        status: event.payload.status,
        message: event.message,
      });
      renderSteps();
      if (event.payload.diff) {
        renderDiff(event.payload.target, event.payload.diff);
      }
      break;
    }

    case "run_finished":
      setStatus(event.payload.success ? "completed" : "failed");
      break;
  }
}

function startStream(jobId) {
  if (state.source) state.source.close();

  const source = new EventSource(`/api/events/${jobId}`);
  state.source = source;

  source.addEventListener("run", (message) => {
    handleEvent(JSON.parse(message.data));
  });

  source.addEventListener("done", (message) => {
    const job = JSON.parse(message.data);
    setStatus(job.status);
    if (job.error) {
      const line = document.createElement("div");
      line.textContent = job.error;
      line.style.color = "var(--fail)";
      $("log").appendChild(line);
    }
    source.close();
    state.source = null;
    $("run-button").disabled = false;
  });

  // Without this the browser silently retries a closed stream.
  source.onerror = () => {
    if (source.readyState === EventSource.CLOSED) {
      state.source = null;
      $("run-button").disabled = false;
    }
  };
}

$("run-button").addEventListener("click", async () => {
  const objective = $("objective").value.trim();
  if (!objective) return;

  $("run-button").disabled = true;
  state.steps.clear();
  $("steps").innerHTML = "";
  $("diffs").innerHTML = "";
  $("log").innerHTML = "";
  $("run-empty").classList.add("hidden");
  $("run-panel").classList.remove("hidden");
  setStatus("running");
  renderStages(null, false);

  try {
    const body = await api("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        objective,
        model: $("model-select").value,
        context_tokens: Number($("run-context").value) || 12000,
      }),
    });
    state.jobId = body.job_id;
    startStream(body.job_id);
  } catch (error) {
    setStatus("error");
    log({ sequence: 0, kind: "error", message: error.message });
    $("run-button").disabled = false;
  }
});

$("index-button").addEventListener("click", async () => {
  const button = $("index-button");
  button.disabled = true;
  button.textContent = "Indexing...";
  try {
    const result = await api("/api/index", { method: "POST" });
    button.textContent = `${result.indexed} files, ${result.nodes} nodes`;
  } catch (error) {
    button.textContent = "Index failed";
    console.error(error);
  } finally {
    setTimeout(() => {
      button.textContent = "Index";
      button.disabled = false;
    }, 2500);
  }
});

// ---------------------------------------------------------
// Context
// ---------------------------------------------------------

$("context-button").addEventListener("click", async () => {
  const objective = $("context-objective").value.trim();
  if (!objective) return;

  try {
    const data = await api(
      `/api/context?objective=${encodeURIComponent(objective)}` +
      `&context_tokens=${Number($("context-budget").value) || 12000}`
    );

    $("context-summary").textContent =
      `Budget ${data.budget} tokens\n` +
      `Selected ${data.estimated_tokens} tokens across ${data.items.length} items`;

    $("context-items").innerHTML = data.items
      .map(
        (item) => `
        <div class="item">
          <div class="item-head">
            <span class="item-type">${escapeHtml(item.type)}</span>
            <span class="item-tokens">${escapeHtml(item.tokens)} tokens</span>
          </div>
          <div class="step-desc">${escapeHtml(item.source)}</div>
        </div>`
      )
      .join("");
  } catch (error) {
    $("context-summary").textContent = error.message;
    $("context-items").innerHTML = "";
  }
});

// ---------------------------------------------------------
// Session
// ---------------------------------------------------------

async function loadSession() {
  try {
    const s = await api("/api/session");
    $("session-body").textContent =
      `Session   ${s.session_id}\n` +
      `Status    ${s.status}\n` +
      `Runs      ${s.total_runs} (${s.successful_runs} succeeded, ${s.failed_runs} failed)\n\n` +
      `Modified files\n${(s.modified_files.length ? s.modified_files : ["  none"]).map((f) => "  " + f).join("\n")}\n\n` +
      `Outstanding TODOs\n${(s.outstanding_todos.length ? s.outstanding_todos : ["  none"]).map((t) => "  " + t).join("\n")}`;
  } catch (error) {
    $("session-body").textContent = error.message;
  }
}

// ---------------------------------------------------------
// Settings
// ---------------------------------------------------------

function modelCeiling(name) {
  const found = state.models.find((m) => m.name === name);
  return found && found.context_length ? found.context_length : null;
}

function applyCeiling() {
  const name = $("settings-model").value;
  const ceiling = modelCeiling(name);
  const slider = $("settings-context");

  if (ceiling) {
    slider.max = ceiling;
    if (Number(slider.value) > ceiling) slider.value = ceiling;
    $("context-ceiling").textContent =
      `${name} reports a ${ceiling.toLocaleString()} token context window. ` +
      `The budget cannot exceed it.`;
    $("context-ceiling").className = "hint";
  } else {
    slider.max = 128000;
    $("context-ceiling").textContent =
      `Context window for ${name} is unknown — Ollama may be unreachable.`;
    $("context-ceiling").className = "hint error";
  }
  $("settings-context-value").textContent =
    Number(slider.value).toLocaleString();
}

async function loadModels() {
  try {
    const data = await api("/api/models");
    state.models = data.models || [];
  } catch {
    state.models = [];
  }

  const options = state.models
    .map((m) => `<option value="${escapeHtml(m.name)}">${escapeHtml(m.name)}</option>`)
    .join("");

  $("model-select").innerHTML = options;
  $("settings-model").innerHTML = options;
}

async function loadSettings() {
  await loadModels();
  try {
    const config = await api("/api/settings");
    $("settings-provider").value = config.model_provider;
    if (config.default_model) $("settings-model").value = config.default_model;

    // The ceiling must be raised before the value is assigned.
    // A range input clamps to its current max on write, so
    // setting the value first silently collapses it to the
    // minimum and the saved budget is lost.
    $("settings-context").max =
      modelCeiling($("settings-model").value) || 128000;
    $("settings-context").value = config.context_tokens;

    applyCeiling();
    $("settings-status").textContent = "";
  } catch (error) {
    $("settings-status").textContent = error.message;
    $("settings-status").className = "hint error";
  }
}

$("settings-model").addEventListener("change", applyCeiling);
$("settings-context").addEventListener("input", applyCeiling);

$("settings-save").addEventListener("click", async () => {
  try {
    await api("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        default_model: $("settings-model").value,
        context_tokens: Number($("settings-context").value),
      }),
    });
    $("settings-status").textContent = "Saved.";
    $("settings-status").className = "hint ok";
    $("run-context").value = $("settings-context").value;
  } catch (error) {
    $("settings-status").textContent = error.message;
    $("settings-status").className = "hint error";
  }
});

// ---------------------------------------------------------
// Boot
// ---------------------------------------------------------

(async function boot() {
  await loadModels();
  try {
    const config = await api("/api/settings");
    $("workspace-label").textContent = config.project_name;
    $("run-context").value = config.context_tokens;
    if (config.default_model) $("model-select").value = config.default_model;
  } catch {
    $("workspace-label").textContent = "not initialized";
    $("run-context").value = 12000;
  }
})();
