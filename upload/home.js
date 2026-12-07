"use strict";
// The home page of scripts/app.py: the samples, the upload box and, on this computer, the YouTube box.
// Every text from a user or a server goes in with textContent, never as HTML.

function byId(id) {
  return document.getElementById(id);
}

function say(text, isError) {
  const message = byId("upload-message");
  message.hidden = false;
  message.textContent = text;
  message.className = isError ? "message error" : "message";
}

// The pipeline counts its limits in frames at 29.97 fps, so other rates are refused (padel.app_rules.FRAME_RATES).
const FRAME_RATES_NOTE = "Broadcast footage at 30 or 60 frames per second (29.97 and 59.94 included). " +
  "Other frame rates aren't supported yet.";

function describeLimits(config) {
  const length = config.max_seconds < 120 ? `${config.max_seconds} seconds` : `${config.max_seconds / 60} minutes`;
  const size = config.max_mb ? ` and ${config.max_mb} MB` : "";
  return `mp4, mov or mkv; up to ${length}${size}. ${FRAME_RATES_NOTE}`;
}

function showSamples(clips) {
  byId("samples").replaceChildren(...clips.map((clip) => {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = `/samples/${encodeURIComponent(clip.id)}/`;
    link.textContent = clip.title;
    item.append(link);
    return item;
  }));
}

// The upload with its progress (XMLHttpRequest reports bytes sent; fetch does not), then the run's own page.
function sendFile(file) {
  const request = new XMLHttpRequest();
  request.open("POST", "/api/upload");
  request.setRequestHeader("X-Filename", file.name);
  request.upload.onprogress = (event) => {
    if (event.lengthComputable) {
      say(`Uploading ${file.name}: ${Math.round((100 * event.loaded) / event.total)}%`, false);
    }
  };
  request.onload = () => {
    const answer = JSON.parse(request.responseText || "{}");
    if (answer.id) {
      window.location.href = `/run/${answer.id}/`;
    } else {
      say(answer.error || `The upload failed (HTTP ${request.status}).`, true);
    }
  };
  request.onerror = () => say("The upload failed: the connection dropped. Please try again.", true);
  say(`Uploading ${file.name}…`, false);
  request.send(file);
}

async function sendLink(event) {
  event.preventDefault();
  const body = { url: byId("link").value, start: byId("start").value, end: byId("end").value };
  const response = await fetch("/api/link", { method: "POST", body: JSON.stringify(body) });
  const answer = await response.json();
  if (answer.id) {
    window.location.href = `/run/${answer.id}/`;
  } else {
    say(answer.error || `HTTP ${response.status}`, true);
  }
}

async function listRuns() {
  const runs = await (await fetch("/api/runs")).json();
  byId("earlier").hidden = runs.length === 0;
  byId("runs").replaceChildren(...runs.map((run) => {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = `/run/${encodeURIComponent(run.id)}/`;
    link.textContent = run.source || run.id;
    item.append(link, ` · ${run.state}${run.message ? `: ${run.message}` : ""}`);
    return item;
  }));
}

function wireDrop() {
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
}

// Today's processing cap is reached (hosted mode): say so where the upload box was. The samples still open.
function closeForToday(message) {
  byId("closed").hidden = false;
  byId("closed").textContent = message;
  byId("drop").hidden = true;
}

async function init() {
  const config = await (await fetch("/api/config")).json();
  byId("limits").textContent = describeLimits(config);
  byId("link-form").hidden = !config.youtube;
  byId("link-note").hidden = !config.youtube;
  byId("hosted-youtube").hidden = config.youtube;
  byId("privacy").hidden = !config.keep_hours;
  byId("link-form").addEventListener("submit", sendLink);
  if (config.closed_for_today) {
    closeForToday(config.closed_message);
  } else {
    wireDrop();
  }
  const samples = await fetch("/samples/clips.json");
  showSamples(samples.ok ? (await samples.json()).clips : []);
  if (config.list_runs) {
    listRuns();
  }
}

init();
