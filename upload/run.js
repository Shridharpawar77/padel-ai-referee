"use strict";
// A run's own page (/run/<id>/) while it waits or runs: the stage, the time left, the place in the queue and the
// cancel button. When the run is done the page reloads, and the server sends the referee's viewer instead.

const POLL_MS = 3000;          // how often the run's status is asked for
const ENDED = ["refused", "failed", "no_court", "no_clip", "cancelled", "interrupted"];

function byId(id) {
  return document.getElementById(id);
}

function jobId() {
  return window.location.pathname.split("/")[2];
}

function minutes(seconds) {
  return seconds < 90 ? `${Math.round(seconds)} s` : `${Math.round(seconds / 60)} min`;
}

// The stage list: finished stages ticked, the current one in bold, later ones grey.
function showStages(run) {
  byId("stages").replaceChildren(...run.stages.map(([name, words], k) => {
    const item = document.createElement("li");
    const done = run.done.includes(name);
    const current = !done && run.state === "running" && run.stage === "pipeline" && run.done.length === k;
    item.textContent = `${done ? "✓ " : ""}${words}`;
    item.title = name;
    item.className = done ? "done" : current ? "current" : "";
    return item;
  }));
}

// One line saying where the run is: in the queue, the step before the pipeline, the time so far and left, or
// how it ended, in plain words.
function statusLine(run) {
  if (run.state === "queued") {
    const place = run.queue_position;
    return place === 1 ? "Waiting: yours is next, after the run going now." :
      `Waiting: ${place - 1} clip${place === 2 ? "" : "s"} ahead of yours, plus the run going now.`;
  }
  if (run.state === "running" && run.stage === "pipeline") {
    // No estimate (null) once a stage runs past it: never "0 s left" while work is still going on.
    const left = run.left_s === null || run.left_s === undefined ? "finishing this stage" :
      `about ${minutes(run.left_s)} left`;
    return `Running: ${minutes(run.elapsed_s)} so far, ${left} (estimated from the stages done so far).`;
  }
  if (run.state === "running") {
    return `${run.stage[0].toUpperCase()}${run.stage.slice(1)}…`;
  }
  return run.message || run.state;
}

async function follow() {
  const response = await fetch(`/api/status/${jobId()}`);
  if (!response.ok) {
    byId("run-message").textContent = "This run does not exist (or it was deleted 24 hours after it ended).";
    return;
  }
  const run = await response.json();
  byId("run-title").textContent = `Your clip: ${run.source || run.id}`;
  byId("run-message").textContent = statusLine(run);
  byId("run-message").className = ENDED.includes(run.state) ? "message error" : "message";
  showStages(run);
  const cancel = byId("cancel");
  cancel.hidden = !["queued", "running"].includes(run.state);
  if (run.state === "done") {
    window.location.reload();
  } else if (!ENDED.includes(run.state)) {
    setTimeout(follow, POLL_MS);
  }
}

byId("cancel").addEventListener("click", async () => {
  byId("cancel").disabled = true;
  await fetch(`/api/cancel/${jobId()}`, { method: "POST" });
  byId("cancel").disabled = false;
  follow();
});

follow();
