"use strict";
// A run's own page (/run/<id>/) while it waits or runs: the steps, a progress bar, the time left, the place in the
// queue and the cancel button. When the run is done the page reloads, and the server sends the referee's viewer
// instead. Every text from the server goes in with textContent.

const POLL_MS = 3000;          // how often the run's status is asked for
const ENDED = ["refused", "failed", "no_court", "no_clip", "cancelled", "interrupted"];
// Session O: the pipeline's 18 stages (scripts/run_clip.py) as six steps in plain words; the full list stays under
// "Every stage of the pipeline". A stage missing here shows only in that list.
const STEPS = [
  ["Getting your video ready", []],
  ["Finding the live play", ["detect_shots", "shot_features", "prelabel_shots"]],
  ["Finding the court", ["fit_court", "check_court_jumps"]],
  ["Tracking the players", ["players_detect", "players_assign", "identities"]],
  ["Tracking the ball", ["ball_wasb", "ball_tracks", "cameras", "flights"]],
  ["Logging the rally and making the calls", ["contacts", "rallies", "scouting", "demo", "page_data", "overlay_video"]],
];
// The step before the pipeline, in plain words (scripts/app.py writes these stages).
const PREPARE_WORDS = { "fetching the link": "Downloading the part of the video you asked for…",
                        "rewriting at 29.97 fps, 1080p": "Preparing the video…" };
// What to do next when a run ends without results, by its state (and, for a refusal, the words of its message).
const NEXT_STEPS = {
  no_court: "Try a clip from the main broadcast camera behind one end of the court, like the samples.",
  no_clip: "Try a longer clip with at least one rally of 6 seconds or more from the main camera.",
  failed: "Please try again; if it fails again, try another clip.",
  cancelled: "Start again from the home page whenever you like.",
  interrupted: "Send the clip again from the home page.",
  refused: "Check the limits on the home page, then try again with another clip or part.",
};

// A link's download refused (YouTube often blocks servers): what to do, per mode. Never cookies or accounts.
const YOUTUBE_NEXT = { hosted: "Download the part you need and upload it here, or run the app on your own computer.",
                       local: "Download the part you need and upload it here." };

function byId(id) {
  return document.getElementById(id);
}

function jobId() {
  return window.location.pathname.split("/")[2];
}

function minutes(seconds) {
  return seconds < 90 ? `${Math.round(seconds)} s` : `${Math.round(seconds / 60)} min`;
}

function inPipeline(run) {
  return run.state === "running" && run.stage === "pipeline";
}

// Every stage, as before: finished stages ticked, the current one in bold, later ones grey.
function showStages(run) {
  byId("stages").replaceChildren(...run.stages.map(([name, words], k) => {
    const item = document.createElement("li");
    const done = run.done.includes(name);
    const current = !done && inPipeline(run) && run.done.length === k;
    item.textContent = `${done ? "✓ " : ""}${words}`;
    item.title = name;
    item.className = done ? "done" : current ? "current" : "";
    return item;
  }));
}

// The six steps: done when all their stages are done; the first one not done is current while the run goes on.
function showStepper(run) {
  const started = inPipeline(run) || run.done.length > 0 || run.state === "done";
  const states = STEPS.map(([, stages], k) => (k === 0 ? started : stages.every((name) => run.done.includes(name))));
  const going = ["queued", "running"].includes(run.state);
  const current = going && run.state === "running" ? states.indexOf(false) : -1;
  byId("stepper").replaceChildren(...STEPS.map(([words], k) => {
    const item = document.createElement("li");
    item.className = states[k] ? "done" : k === current ? "current" : "";
    const marker = document.createElement("span");
    marker.className = "marker";
    marker.textContent = states[k] ? "✓" : "";
    const label = document.createElement("span");
    label.textContent = words;
    item.append(marker, label);
    return item;
  }));
}

// The bar: the share of the estimated time already spent while the pipeline runs (session H's estimate); the share of
// stages done when no estimate exists; full when done; a moving stripe while the run waits its turn.
function showProgress(run) {
  const bar = byId("progress-bar");
  byId("progress").hidden = ENDED.includes(run.state);   // a run that stopped has no progress to show
  byId("progress").classList.toggle("waiting", run.state === "queued");
  let share = run.state === "done" ? 1 : run.done.length / Math.max(1, run.stages.length);
  if (inPipeline(run) && run.left_s !== null && run.left_s !== undefined) {
    share = run.elapsed_s / (run.elapsed_s + run.left_s);
  }
  if (run.state === "queued") {
    bar.style.removeProperty("width");
    return;
  }
  bar.style.width = `${Math.round(100 * share)}%`;
  byId("progress").setAttribute("aria-valuenow", String(Math.round(100 * share)));
}

// One line saying where the run is: in the queue, the step before the pipeline, the time so far, or how it ended,
// in plain words.
function statusLine(run) {
  if (run.state === "queued") {
    const place = run.queue_position;
    return place === 1 ? "Waiting: yours is next, after the run going now." :
      `Waiting: ${place - 1} clip${place === 2 ? "" : "s"} ahead of yours, plus the run going now.`;
  }
  if (inPipeline(run)) {
    return `Running: ${minutes(run.elapsed_s)} so far.`;
  }
  if (run.state === "running") {
    return PREPARE_WORDS[run.stage] || `${run.stage[0].toUpperCase()}${run.stage.slice(1)}…`;
  }
  return run.message || run.state;
}

// The time left (session H's estimate, from the stages done so far); never "0 s" while work still goes on.
function timeLeft(run) {
  if (!inPipeline(run)) {
    return "";
  }
  return run.left_s === null || run.left_s === undefined ? "Finishing this stage…" : `About ${minutes(run.left_s)} left`;
}

function showEnd(run) {
  const message = byId("run-message");
  if (!ENDED.includes(run.state)) {
    message.className = "message";
    message.textContent = statusLine(run);
    return;
  }
  message.className = "message error";
  const what = document.createElement("span");
  what.className = "what";
  what.textContent = statusLine(run);
  const next = document.createElement("span");
  next.className = "next";
  const youtube = run.state === "refused" && /download from/.test(run.message || "");
  next.textContent = youtube ? YOUTUBE_NEXT[run.mode] || YOUTUBE_NEXT.local : NEXT_STEPS[run.state] || "";
  message.replaceChildren(what, next);
}

async function follow() {
  const response = await fetch(`/api/status/${jobId()}`);
  if (!response.ok) {
    byId("run-message").className = "message error";
    byId("run-message").textContent = "This run does not exist (or it was deleted 24 hours after it ended).";
    byId("home-link").hidden = false;
    return;
  }
  const run = await response.json();
  byId("run-title").textContent = run.source || run.id;
  byId("run-kicker").textContent = run.state === "queued" ? "Your clip · waiting its turn" :
    ENDED.includes(run.state) ? "Your clip · stopped" : "Your clip · being analysed";
  showEnd(run);
  byId("time-left").textContent = timeLeft(run);
  showProgress(run);
  showStepper(run);
  showStages(run);
  const going = ["queued", "running"].includes(run.state);
  byId("cancel").hidden = !going;
  byId("home-link").hidden = going;
  if (run.state === "done") {
    window.location.reload();
  } else if (!ENDED.includes(run.state)) {          // queued, running, or "new" for an instant before "queued"
    setTimeout(follow, POLL_MS);
  }
}

byId("cancel").addEventListener("click", async () => {
  byId("cancel").disabled = true;
  await fetch(`/api/cancel/${jobId()}`, { method: "POST" });
  byId("cancel").disabled = false;
  follow();
});

// Session Q: the ⓘ beside the title opens on hover and focus (style.css) and toggles on a tap.
document.addEventListener("click", (event) => {
  const info = event.target.closest ? event.target.closest(".info") : null;
  for (const open of document.querySelectorAll(".info.open")) {
    if (open !== info) {
      open.classList.remove("open");
    }
  }
  if (info) {
    info.classList.toggle("open");
  }
});

follow();
