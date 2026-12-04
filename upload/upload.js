"use strict";
// The drop page of scripts/app.py: send a video file or a link, follow the run's stages, then open its page.

const POLL_MS = 3000;          // how often the run's status is asked for

function byId(id) {
  return document.getElementById(id);
}

function minutes(seconds) {
  return seconds < 90 ? `${Math.round(seconds)} s` : `${Math.round(seconds / 60)} min`;
}

// The stage list: finished stages ticked, the current one in bold, later ones grey.
function showStages(run) {
  const list = byId("stages");
  list.replaceChildren(...run.stages.map((name) => {
    const item = document.createElement("li");
    const done = run.done.includes(name);
    const current = !done && run.state === "running" && run.stage === "pipeline" && run.done.length === run.stages.indexOf(name);
    item.textContent = `${done ? "✓ " : ""}${name}`;
    item.className = done ? "done" : current ? "current" : "";
    return item;
  }));
}

// One line saying where the run is: the step before the pipeline, the time so far and left, or the outcome.
function statusLine(run) {
  if (run.state === "running" && run.stage === "pipeline") {
    // No estimate (null) once a stage runs past it: never "0 s left" while work is still going on.
    const left = run.left_s === null ? "finishing this stage" : `about ${minutes(run.left_s)} left`;
    return `Running the pipeline: ${minutes(run.elapsed_s)} so far, ${left} (estimated from the stages done so far).`;
  }
  if (run.state === "running") {
    return `${run.stage[0].toUpperCase()}${run.stage.slice(1)}…`;
  }
  if (run.state === "queued") {
    return "Waiting for the run before it to finish (one at a time on this Mac).";
  }
  return run.message || run.state;
}

async function follow(name) {
  byId("progress").hidden = false;
  byId("run-title").textContent = `Run ${name}`;
  const response = await fetch(`/api/status/${name}`);
  const run = await response.json();
  byId("run-message").textContent = statusLine(run);
  byId("run-message").className = run.state;
  showStages(run);
  const cancel = byId("cancel");
  cancel.hidden = !["queued", "running"].includes(run.state);
  cancel.onclick = async () => {
    cancel.disabled = true;
    await fetch(`/api/cancel/${name}`, { method: "POST" });
    cancel.disabled = false;
    follow(name);
  };
  if (run.state === "done" && run.page) {
    window.location.href = `/runs/${name}/`;
    return;
  }
  if (["queued", "running"].includes(run.state)) {
    setTimeout(() => follow(name), POLL_MS);
  } else {
    listRuns();
  }
}

async function sendFile(file) {
  byId("progress").hidden = false;
  byId("run-title").textContent = `Uploading ${file.name}…`;
  const response = await fetch("/api/upload", { method: "POST", headers: { "X-Filename": file.name }, body: file });
  const { name } = await response.json();
  follow(name);
}

async function sendLink(event) {
  event.preventDefault();
  const response = await fetch("/api/link", { method: "POST", body: JSON.stringify({ url: byId("link").value }) });
  const answer = await response.json();
  if (answer.error) {
    byId("progress").hidden = false;
    byId("run-message").textContent = answer.error;
    return;
  }
  follow(answer.name);
}

async function listRuns() {
  const runs = await (await fetch("/api/runs")).json();
  byId("runs").replaceChildren(...runs.map((run) => {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.textContent = run.name;
    link.href = run.page ? `/runs/${run.name}/` : "#";
    link.addEventListener("click", (event) => {
      if (!run.page) {
        event.preventDefault();
        follow(run.name);
      }
    });
    item.append(link, ` · ${run.state}${run.message ? `: ${run.message}` : ""}`);
    return item;
  }));
}

function wire() {
  const drop = byId("drop");
  drop.addEventListener("dragover", (event) => { event.preventDefault(); drop.classList.add("over"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("over"));
  drop.addEventListener("drop", (event) => {
    event.preventDefault();
    drop.classList.remove("over");
    if (event.dataTransfer.files.length) {
      sendFile(event.dataTransfer.files[0]);
    }
  });
  byId("file").addEventListener("change", () => byId("file").files.length && sendFile(byId("file").files[0]));
  byId("link-form").addEventListener("submit", sendLink);
  listRuns();
}

wire();
