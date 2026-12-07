"use strict";
// The home page of scripts/app.py: the samples, the upload box and the YouTube box (on this computer).
// Every text from a user or a server goes in with textContent, never as HTML.

// Session O: the footer's links; each shows only once it is set.
const CODE_URL = "https://github.com/Shridharpawar77/padel-ai-referee";
const METHOD_URL = "";
const DECK_URL = "";

function byId(id) {
  return document.getElementById(id);
}

function element(tag, className, text) {
  const el = document.createElement(tag);
  el.className = className;
  if (text !== undefined) {
    el.textContent = text;
  }
  return el;
}

// What to do next after a refusal, picked by the words of the server's message (padel.app_rules, scripts/app.py,
// scripts/run_clip.py); the message itself is shown as it is.
const NEXT_STEPS = [
  [/not a video|mp4, mov or mkv/, "Upload an mp4, mov or mkv file, as exported from your video editor or phone."],
  [/long; the limit/, "Cut the part you want (one rally is plenty) and upload that."],
  [/MB; the limit/, "Export the clip at a lower quality, or cut it shorter."],
  [/fps/, "Export the clip at 30 or 60 frames per second (29.97 and 59.94 work too)."],
  [/16:9/, "Upload the full broadcast picture, without black bars or cropping."],
  [/already waiting|runs in the last hour|share of work/, "Please try again later; the samples above open any time."],
  [/cut off|connection/, "Check your connection and try again."],
  [/colon|minutes:seconds|after the start|seconds long; the page needs/, "Fix the times and run it again."],
  [/yt-dlp|YouTube/, "Download the part you need and upload it here, or run the app on your own computer."],
];

function nextStep(text) {
  const found = NEXT_STEPS.find(([pattern]) => pattern.test(text));
  return found ? found[1] : "Please try again; if it keeps failing, try another clip.";
}

// A message under the upload box (or the link box): a plain line while it works, a card with what to do next when
// something is refused.
function say(text, isError, where = "upload-message") {
  const message = byId(where);
  message.hidden = false;
  message.className = isError ? "message error" : "message";
  if (!isError) {
    message.textContent = text;
    return;
  }
  message.replaceChildren(element("p", "what", text), element("p", "next", nextStep(text)));
}

// The pipeline counts its limits in frames at 29.97 fps, so other rates are refused (padel.app_rules.FRAME_RATES).
const FRAME_RATES_NOTE = "Broadcast footage at 30 or 60 frames per second (29.97 and 59.94 included). " +
  "Other frame rates aren't supported yet.";

function describeLimits(config) {
  const length = config.max_seconds < 120 ? `${config.max_seconds} seconds` : `${config.max_seconds / 60} minutes`;
  const size = config.max_mb ? ` and ${config.max_mb} MB` : "";
  return `mp4, mov or mkv; up to ${length}${size}. ${FRAME_RATES_NOTE}`;
}

// A sample's place and tag in plain words, as on the viewer's cards (demo/app.js clipPlace, shortTag).
function samplePlace(clip) {
  if (clip.split === "eval" || clip.split === "dev") {
    return "Rotterdam 2026";
  }
  return /Kuwait/.test(clip.split_label || "") ? "Kuwait 2026" : "Sample";
}

function sampleTag(clip) {
  return { eval: "Held out", dev: "Tuning set" }[clip.split] || "Another match";
}

function clock(seconds) {
  const whole = Math.max(0, Math.floor(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

function sampleStill(clip) {
  const img = document.createElement("img");
  img.alt = "";
  img.src = `/samples/${encodeURIComponent(clip.id)}/${clip.video.replace(/\.mp4$/, ".jpg")}`;
  img.addEventListener("error", () => { img.hidden = true; });   // an older export has no stills: the court shows
  return img;
}

function showSamples(clips) {
  byId("samples").replaceChildren(...clips.map((clip) => {
    const item = document.createElement("li");
    const link = element("a", "clip-card");
    link.href = `/samples/${encodeURIComponent(clip.id)}/`;
    const poster = element("span", "poster");
    poster.append(sampleStill(clip), element("span", "poster-length", clock(clip.n_frames / clip.fps)));
    link.append(poster, element("span", "clip-card-title", samplePlace(clip)),
                element("span", "clip-card-sub", sampleTag(clip)));
    link.title = clip.title;
    item.append(link);
    return item;
  }));
  if (clips.length) {
    byId("watch-sample").href = `/samples/${encodeURIComponent(clips[0].id)}/`;
    byId("hero-picture").replaceChildren(sampleStill(clips[0]));
  }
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
    say(answer.error || `HTTP ${response.status}`, true, "link-message");
  }
}

const ENDED = ["refused", "failed", "no_court", "no_clip", "cancelled", "interrupted"];

async function listRuns() {
  const runs = await (await fetch("/api/runs")).json();
  byId("earlier").hidden = runs.length === 0;
  byId("runs").replaceChildren(...runs.map((run) => {
    const item = document.createElement("li");
    const link = element("a", "", run.source || run.id);
    link.href = `/run/${encodeURIComponent(run.id)}/`;
    const pill = element("span", `state-pill ${run.state === "done" ? "done" : ENDED.includes(run.state) ? "ended" : ""}`,
                         run.state);
    item.append(link, pill);
    if (run.message) {
      item.append(element("span", "note", run.message));
    }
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
  drop.addEventListener("keydown", (event) => {           // the box is a label: Enter or space opens the picker
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      byId("file").click();
    }
  });
  byId("file").addEventListener("change", () => byId("file").files.length && sendFile(byId("file").files[0]));
}

// Today's processing cap is reached (hosted mode): say so where the upload box was. The samples still open.
function closeForToday(message) {
  byId("closed").hidden = false;
  byId("closed").replaceChildren(element("p", "what", message),
                                 element("p", "next", "The samples above still open, with all their results."));
  byId("drop").hidden = true;
}

function showFooterLinks() {
  byId("footer-links").replaceChildren(...[["Code, labels and every result", CODE_URL], ["Method", METHOD_URL],
                                           ["Deck", DECK_URL]].filter(([, url]) => url).map(([words, url]) => {
    const link = element("a", "", words);
    link.href = url;
    return link;
  }));
}

async function init() {
  showFooterLinks();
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
