"use strict";
// Demo page: a clip with its overlay, the event log as a clickable table, and the scouting panel.
//
// Data per clip (demo/README.md): data/<clip>/overlay.json, events.json, scouting.json.
// Frame numbers in those files are SOURCE frames of the original video; the clip
// starts at clip.first_source_frame. The overlay follows the video with
// requestVideoFrameCallback: clip frame = round(mediaTime * fps).

const TRAIL_FRAMES = 12;                 // ball positions kept in the trail (0.4 s)
const MINIMAP_PX_PER_M = 14;             // 10 m x 20 m court -> 140 x 280 px
const MINIMAP_MARGIN_PX = 10;
const HEATMAP_PX_PER_CELL = 4;
const COURT = { width: 10, length: 20, net: 10, serviceNear: 3.05, serviceFar: 16.95 };
const CALL_ANSWERS = {
  in_out: ["in", "out"], lands_in_box: ["yes", "no"], below_waist: ["yes", "no"],
  bounce_behind_line: ["yes", "no"], server_behind_line: ["yes", "no"], serve: ["legal", "fault"],
};
const SLOT_COLOURS = { near_left: "#ffd166", near_right: "#06d6a0", far_left: "#ef476f", far_right: "#a78bfa" };

const state = { clip: null, frames: new Map(), events: null, scouting: null, currentFrame: null };

function byId(id) {
  return document.getElementById(id);
}

async function loadJson(path) {
  const response = await fetch(path);
  if (!response.ok) {
    throw new Error(`${path}: HTTP ${response.status}`);
  }
  return response.json();
}

// ------------------------------------------------------------------ frames

// mediaTime (requestVideoFrameCallback) is the shown frame's own timestamp, k / fps: round it.
function frameFromMediaTime(mediaTime) {
  return Math.round(mediaTime * state.clip.fps) + state.clip.first_source_frame;
}

// currentTime can be anywhere inside the shown frame's interval [k / fps, (k + 1) / fps): floor it.
// (Rounding would turn a seek to the middle of frame k into k + 1.)
function frameFromCurrentTime(currentTime) {
  return Math.floor(currentTime * state.clip.fps) + state.clip.first_source_frame;
}

function seekToSourceFrame(frame) {
  const video = byId("video");
  video.pause();
  // Aim at the middle of the frame, so rounding never lands on its neighbour.
  video.currentTime = (frame - state.clip.first_source_frame + 0.5) / state.clip.fps;
}

function showFrame(frame) {
  if (frame === state.currentFrame) {
    return;
  }
  state.currentFrame = frame;
  const seconds = (frame / state.clip.fps).toFixed(2);
  byId("frame-readout").textContent = `frame ${frame} (${seconds} s)`;
  drawOverlay(frame);
  drawMinimap(frame);
  highlightRows(frame);
}

function startFrameLoop() {
  const video = byId("video");
  if ("requestVideoFrameCallback" in HTMLVideoElement.prototype) {
    const onFrame = (now, metadata) => {
      showFrame(frameFromMediaTime(metadata.mediaTime));
      video.requestVideoFrameCallback(onFrame);
    };
    video.requestVideoFrameCallback(onFrame);
  } else {
    // Older browsers: poll the playhead on every animation frame.
    const tick = () => {
      showFrame(frameFromCurrentTime(video.currentTime));
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }
  video.addEventListener("seeked", () => showFrame(frameFromCurrentTime(video.currentTime)));
}

// ----------------------------------------------------------------- overlay

function drawOverlay(frame) {
  const canvas = byId("overlay");
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const entry = state.frames.get(frame);
  if (entry && byId("show-players").checked) {
    ctx.lineWidth = 3;
    ctx.font = "28px system-ui, sans-serif";
    for (const player of entry.players) {
      const [x1, y1, x2, y2] = player.box;
      ctx.strokeStyle = ctx.fillStyle = SLOT_COLOURS[player.slot] || "#fff";
      ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
      ctx.fillText(player.slot || "?", x1, y1 - 8);
    }
  }
  if (byId("show-ball").checked) {
    for (let k = TRAIL_FRAMES; k >= 0; k -= 1) {
      const past = state.frames.get(frame - k);
      if (past && past.ball) {
        ctx.fillStyle = `rgba(255, 230, 0, ${1 - k / (TRAIL_FRAMES + 1)})`;
        ctx.beginPath();
        ctx.arc(past.ball[0], past.ball[1], k === 0 ? 10 : 6, 0, 2 * Math.PI);
        ctx.fill();
      }
    }
  }
}

function courtToMinimap(x, y) {
  // Near end (y = 0) at the bottom, as the main camera sees the court.
  return [MINIMAP_MARGIN_PX + x * MINIMAP_PX_PER_M,
          MINIMAP_MARGIN_PX + (COURT.length - y) * MINIMAP_PX_PER_M];
}

function drawCourtLines(ctx) {
  const lines = [
    [0, 0, COURT.width, 0], [0, COURT.length, COURT.width, COURT.length],
    [0, 0, 0, COURT.length], [COURT.width, 0, COURT.width, COURT.length],
    [0, COURT.serviceNear, COURT.width, COURT.serviceNear], [0, COURT.serviceFar, COURT.width, COURT.serviceFar],
    [COURT.width / 2, COURT.serviceNear, COURT.width / 2, COURT.serviceFar],
  ];
  ctx.strokeStyle = "#fff";
  ctx.lineWidth = 1;
  for (const [x1, y1, x2, y2] of lines) {
    ctx.beginPath();
    ctx.moveTo(...courtToMinimap(x1, y1));
    ctx.lineTo(...courtToMinimap(x2, y2));
    ctx.stroke();
  }
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(...courtToMinimap(0, COURT.net));
  ctx.lineTo(...courtToMinimap(COURT.width, COURT.net));
  ctx.stroke();
}

function bounceColour(call) {
  if (!call || call.decision === "abstain") {
    return "#bbb";
  }
  return call.decision === "in" ? "#2ecc71" : "#e74c3c";
}

function drawMinimap(frame) {
  const canvas = byId("minimap");
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  drawCourtLines(ctx);
  for (const rally of state.events.rallies) {
    for (const event of rally.events) {
      if (event.surface === "floor" && event.court_m && event.frame <= frame) {
        const inOut = event.calls.find((call) => call.kind === "in_out");
        ctx.fillStyle = bounceColour(inOut);
        ctx.beginPath();
        ctx.arc(...courtToMinimap(event.court_m[0], event.court_m[1]), 4, 0, 2 * Math.PI);
        ctx.fill();
      }
    }
  }
  const entry = state.frames.get(frame);
  for (const player of entry ? entry.players : []) {
    if (player.court_m) {
      ctx.fillStyle = SLOT_COLOURS[player.slot] || "#fff";
      ctx.beginPath();
      ctx.arc(...courtToMinimap(player.court_m[0], player.court_m[1]), 6, 0, 2 * Math.PI);
      ctx.fill();
    }
  }
}

// ------------------------------------------------------------ event table

function leaning(call) {
  if (call.kind === "rally_outcome") {
    return call.evidence.winner_if_called;
  }
  const answers = CALL_ANSWERS[call.kind];
  if (!answers) {
    return null;
  }
  return call.p >= 0.5 ? answers[0] : answers[1];
}

function describeEvent(event) {
  const parts = [event.type.replace("_", " ")];
  if (event.surface) {
    parts.push(event.surface);
  }
  if (event.side) {
    parts.push(`(${event.side})`);
  }
  if (event.player_slot) {
    parts.push(event.player_slot);
  }
  return parts.join(" ");
}

function tableRow(frame, timeS, what, call) {
  const row = document.createElement("tr");
  const evidenceFrame = call && call.evidence && call.evidence.frame !== undefined ? call.evidence.frame : frame;
  row.dataset.frame = evidenceFrame;
  const cells = [timeS.toFixed(2), String(frame), what, call ? call.kind : "–", "", "", call ? call.reason : ""];
  if (call && call.decision === "abstain") {
    const lean = leaning(call);
    cells[4] = lean ? `abstained (leans ${lean})` : "abstained";
    cells[5] = `${(100 * call.confidence).toFixed(0)}% (below the bar)`;
  } else if (call) {
    cells[4] = call.decision;
    cells[5] = `${(100 * call.confidence).toFixed(0)}%`;
  }
  cells.forEach((text, i) => {
    const cell = document.createElement("td");
    cell.textContent = text;
    if (i === 4 && call && call.decision === "abstain") {
      cell.className = "abstained";
    }
    row.append(cell);
  });
  row.addEventListener("click", () => seekToSourceFrame(evidenceFrame));
  return row;
}

function renderEventTable() {
  const body = byId("events").querySelector("tbody");
  body.replaceChildren();
  for (const rally of state.events.rallies) {
    for (const event of rally.events) {
      if (event.calls.length === 0) {
        body.append(tableRow(event.frame, event.time_s, describeEvent(event), null));
      }
      for (const call of event.calls) {
        body.append(tableRow(event.frame, event.time_s, describeEvent(event), call));
      }
    }
    if (rally.outcome) {
      const frame = rally.outcome.evidence.frame !== undefined ? rally.outcome.evidence.frame : rally.end_frame - 1;
      body.append(tableRow(frame, frame / state.clip.fps, `point (${rally.rally_id})`, rally.outcome));
    }
  }
}

function highlightRows(frame) {
  for (const row of byId("events").querySelectorAll("tbody tr")) {
    row.classList.toggle("current", Number(row.dataset.frame) === frame);
  }
}

// ---------------------------------------------------------------- scouting

const METRIC_LABELS = {
  zone_share: "Time at net / transition / back",
  partner_distance_m: "Distance to partner",
  distance_m_per_min: "Distance per minute",
  sprints_per_min: "Sprints per minute",
  accelerations_per_min: "Accelerations per minute",
  lateral_share: "Lateral share of distance",
  winners: "Winners",
  errors: "Errors",
  forced_vs_unforced: "Forced vs unforced errors",
};

function formatValue(name, value) {
  if (value === null || value === undefined) {
    return "n/a";
  }
  if (name === "zone_share") {
    return ["net", "transition", "back"].map((zone) => `${(100 * value[zone]).toFixed(0)}%`).join(" / ");
  }
  if (name === "lateral_share") {
    return `${(100 * value).toFixed(0)}%`;
  }
  if (name.endsWith("_m")) {
    return `${value.toFixed(1)} m`;
  }
  if (name === "distance_m_per_min") {
    return `${value.toFixed(0)} m`;
  }
  return typeof value === "number" && !Number.isInteger(value) ? value.toFixed(2) : String(value);
}

function metricBlock(name, metric) {
  const block = document.createElement("div");
  block.className = "metric";
  const label = document.createElement("span");
  label.textContent = `${METRIC_LABELS[name] || name}: ${formatValue(name, metric.value)}`;
  const badge = document.createElement("span");
  badge.className = `trust ${metric.trust}`;
  badge.textContent = metric.trust;
  const reason = document.createElement("span");
  reason.className = "reason";
  reason.textContent = metric.reason;
  block.append(label, badge, reason);
  return block;
}

function heatmapCanvas(heatmap) {
  // Rows run from y = 0 (near end) upwards; draw the near end at the bottom.
  const rows = heatmap.value.length;
  const cols = heatmap.value[0].length;
  const canvas = document.createElement("canvas");
  canvas.width = cols * HEATMAP_PX_PER_CELL;
  canvas.height = rows * HEATMAP_PX_PER_CELL;
  canvas.title = `Heatmap (${heatmap.trust}): ${heatmap.reason}`;
  const ctx = canvas.getContext("2d");
  const peak = Math.max(...heatmap.value.flat(), 1e-9);
  heatmap.value.forEach((row, r) => row.forEach((seconds, c) => {
    ctx.fillStyle = `rgba(214, 40, 40, ${seconds / peak})`;
    ctx.fillRect(c * HEATMAP_PX_PER_CELL, (rows - 1 - r) * HEATMAP_PX_PER_CELL, HEATMAP_PX_PER_CELL, HEATMAP_PX_PER_CELL);
  }));
  return canvas;
}

function playerCard(name, panel) {
  const card = document.createElement("div");
  card.className = "card";
  const title = document.createElement("h3");
  title.textContent = `${name} (${panel.tracked_seconds.toFixed(0)} s tracked)`;
  card.append(title, heatmapCanvas(panel.positioning.heatmap_seconds));
  for (const group of ["positioning", "movement", "outcomes"]) {
    for (const [metric, value] of Object.entries(panel[group])) {
      if (metric !== "heatmap_seconds") {
        card.append(metricBlock(metric, value));
      }
    }
  }
  return card;
}

function renderScouting() {
  const container = byId("scouting");
  container.replaceChildren();
  for (const [name, panel] of Object.entries(state.scouting.players)) {
    container.append(playerCard(name, panel));
  }
  const sides = state.scouting.sides;
  const card = document.createElement("div");
  card.className = "card";
  const title = document.createElement("h3");
  title.textContent = "Points won by court end";
  const value = sides.value;
  const text = value.points ? `near ${value.near} / far ${value.far} of ${value.points}` : "no points";
  card.append(title, metricBlock("points by end", { ...sides, value: text }));
  container.append(card);
}

// ------------------------------------------------------------------- start

async function loadClip(clip) {
  const base = `data/${clip.id}/`;
  const [overlay, events, scouting] = await Promise.all(
    ["overlay.json", "events.json", "scouting.json"].map((name) => loadJson(base + name)));
  state.clip = clip;
  state.frames = new Map(overlay.frames.map((entry) => [entry.frame, entry]));
  state.events = events;
  state.scouting = scouting;
  state.currentFrame = null;
  byId("synthetic-banner").hidden = !clip.synthetic;
  const canvas = byId("overlay");
  canvas.width = clip.width;      // draw in source pixels; CSS scales the canvas with the video
  canvas.height = clip.height;
  byId("video").src = clip.video;
  byId("event-json").textContent = JSON.stringify(events, null, 1);
  renderEventTable();
  renderScouting();
  showFrame(clip.first_source_frame);
}

async function init() {
  const { clips } = await loadJson("data/clips.json");
  const picker = byId("clip-picker");
  clips.forEach((clip, i) => {
    const option = document.createElement("option");
    option.value = String(i);
    option.textContent = clip.title;
    picker.append(option);
  });
  picker.addEventListener("change", () => loadClip(clips[Number(picker.value)]).catch(showLoadError));
  for (const id of ["show-ball", "show-players"]) {
    byId(id).addEventListener("change", () => drawOverlay(state.currentFrame));
  }
  byId("step-back").addEventListener("click", () => seekToSourceFrame(state.currentFrame - 1));
  byId("step-forward").addEventListener("click", () => seekToSourceFrame(state.currentFrame + 1));
  await loadClip(clips[0]);
  startFrameLoop();
}

function showLoadError(error) {
  const banner = document.createElement("p");
  banner.className = "banner";
  banner.textContent = `Could not load the demo data (${error.message}). Serve this folder with ` +
    "python -m http.server: opening the file directly blocks fetch.";
  document.body.prepend(banner);
  console.error(error);
}

init().catch(showLoadError);
