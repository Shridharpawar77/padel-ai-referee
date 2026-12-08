"use strict";
// The home page of scripts/app.py: the samples, the upload box and the YouTube box (both modes since session O).
// Every text from a user or a server (a video's title too) goes in with textContent, never as HTML.

// Session O: the footer's links; each shows only once it is set. Session P: the README and docs/deck.pdf (put there by
// scripts/final_links.py).
const CODE_URL = "https://github.com/Shridharpawar77/padel-ai-referee";
const METHOD_URL = "https://github.com/Shridharpawar77/padel-ai-referee#readme";
const DECK_URL = "https://github.com/Shridharpawar77/padel-ai-referee/blob/main/docs/deck.pdf";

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
  [/Only a YouTube video link/, "Paste the link of one YouTube video (on YouTube: Share, then Copy link)."],
  [/live stream/, "Pick a recorded video, or try again once the stream is saved as one."],
  [/Pick a part/, "Fill in Start and End with a part within the limit."],
  [/long; the limit/, "Cut the part you want (one rally is plenty) and upload that."],
  [/MB; the limit/, "Export the clip at a lower quality, or cut it shorter."],
  [/fps|frames per second/, "Use a video at 30 or 60 frames per second (29.97 and 59.94 work too)."],
  [/16:9/, "Upload the full broadcast picture, without black bars or cropping."],
  [/already waiting|in the last hour|share of work/, "Please try again later; the samples above open any time."],
  [/cut off|connection/, "Check your connection and try again."],
  [/colon|minutes:seconds|after the start|seconds long; the page needs|video's end/, "Fix the times and run it again."],
];
// YouTube refused (it often blocks servers, some countries, private or removed videos): never cookies or accounts.
const YOUTUBE_NEXT = { hosted: "Download the part you need and upload it here, or run the app on your own computer.",
                       local: "Download the part you need and upload it here." };
let appMode = "local";                 // set from /api/config

function nextStep(text) {
  if (/YouTube refused|download from|yt-dlp|did not answer/.test(text)) {
    return YOUTUBE_NEXT[appMode] || YOUTUBE_NEXT.local;
  }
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

// Session Q: the sample matches (an app run's precomputed results, matches/ in the exported site), shown first. The app
// serves the site's files under any sample's folder, so they are read through the first sample's.
async function sampleMatches(clips) {
  if (!clips.length) {
    return [];
  }
  const root = `/samples/${encodeURIComponent(clips[0].id)}/`;
  const response = await fetch(`${root}matches/index.json`);
  if (!response.ok) {
    return [];
  }
  const { matches } = await response.json();
  return Promise.all(matches.map(async (match) => {
    const data = await (await fetch(`${root}matches/${encodeURIComponent(match.id)}/data/clips.json`)).json();
    return { ...match, root, first: data.clips[0] };
  }));
}

function matchCard(match) {
  const item = document.createElement("li");
  const link = element("a", "clip-card");
  link.href = `${match.root}#match=${encodeURIComponent(match.id)}`;
  const still = document.createElement("img");
  still.alt = "";
  still.src = `${match.root}matches/${encodeURIComponent(match.id)}/${match.first.video.replace(/\.mp4$/, ".jpg")}`;
  still.addEventListener("error", () => { still.hidden = true; });
  const poster = element("span", "poster");
  poster.append(still, element("span", "poster-length", clock(match.seconds)));
  link.append(poster, element("span", "clip-card-title", match.title), element("span", "clip-card-sub", "Sample match"));
  item.append(link);
  return item;
}

function showSamples(clips, matches = []) {
  byId("samples").replaceChildren(...matches.map(matchCard), ...clips.map((clip) => {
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
  if (byId("link-run").disabled) {
    return;
  }
  byId("link-run").disabled = true;
  say("Checking the link again, then queueing the run…", false, "link-message");
  const body = { url: byId("link").value, start: byId("start").value, end: byId("end").value };
  const response = await fetch("/api/link", { method: "POST", body: JSON.stringify(body) });
  const answer = await response.json();
  if (answer.id) {
    window.location.href = `/run/${answer.id}/`;
    return;
  }
  const field = timeField(answer.error || "");
  if (field) {
    byId("link-message").hidden = true;
    fieldError(field, answer.error);
  } else {
    say(answer.error || `HTTP ${response.status}`, true, "link-message");
  }
  checkPart();
}

// ------------------------------------------------------------------ the YouTube box (session O)
// When a link is entered the page asks the server for its video's details (no download) and shows its title and
// length. Within the mode's limit the times are optional (empty: the video's start and end); over it, Start and End
// are needed and Run stays off until the part is valid. The server checks everything again at submit
// (padel.app_rules.youtube_section); these checks only say it sooner, beside the field they are about.

const DETAILS_WAIT_MS = 600;           // look a link up once the typing pauses this long
const MIN_PART_S = 6;                  // the page's shortest clip (padel.viz.clips.MIN_CLIP_SECONDS)
const SECTION_SLACK_S = 1;             // padel.app_rules.SECTION_SLACK_S: an end may sit this far past the video's
const DOT_MESSAGE = "Write the times with a colon, for example 2:10 and 2:40 (minutes:seconds); a dot is not " +
  "read as one.";
const linkBox = { limit: 600, limitText: "10 minutes", details: null, asked: 0, timer: null };

// Seconds from "75", "1:15" or "1:00:15" (whole seconds), null otherwise: padel.app_rules.parse_time's forms.
function parseClock(text) {
  if (!/^(\d{1,6}|(\d{1,3}:)?\d{1,2}:\d{2})$/.test(text)) {
    return null;
  }
  return text.split(":").reduce((seconds, part) => seconds * 60 + Number(part), 0);
}

// A length as the server writes it ("1:52:10", "7:26").
function lengthText(seconds) {
  const whole = Math.round(seconds);
  const hours = Math.floor(whole / 3600);
  const rest = whole % 3600;
  const mmss = `${Math.floor(rest / 60)}:${String(rest % 60).padStart(2, "0")}`;
  return hours ? `${hours}:${mmss.padStart(5, "0")}` : mmss;
}

// A part's length as padel.app_rules.too_long writes it: seconds under 2 minutes, else minutes.
function clipLength(seconds) {
  return seconds < 120 ? `${Math.round(seconds)} seconds` : `${(seconds / 60).toFixed(1)} minutes`;
}

// The field a server's refusal is about, from its words; null when it is about neither time.
function timeField(text) {
  if (text.startsWith("Write the times with a colon")) {
    return byId("start").value.includes(".") ? "start" : "end";
  }
  if (/^The start /.test(text)) {
    return "start";
  }
  return /^(The end |This part is |This clip is |Give the start)/.test(text) ? "end" : null;
}

function fieldError(field, text) {
  byId(`${field}-error`).hidden = !text;
  byId(`${field}-error`).textContent = text || "";
  byId(field).setAttribute("aria-invalid", text ? "true" : "false");
}

// What is wrong with the part, as { field, text }, or null: the server's rules with the video's length.
function partProblem() {
  const startText = byId("start").value.trim();
  const endText = byId("end").value.trim();
  const duration = linkBox.details.duration_s;
  for (const [field, text] of [["start", startText], ["end", endText]]) {
    if (text.includes(".")) {
      return { field, text: DOT_MESSAGE };
    }
    if (text && parseClock(text) === null) {
      return { field, text: "Give the start and the end as minutes:seconds, for example 1:00 and 1:20." };
    }
  }
  const start = startText ? parseClock(startText) : 0;
  const end = endText ? parseClock(endText) : duration;
  if (start >= duration) {
    return { field: "start", text: `The start (${lengthText(start)}) is after the video's end (${lengthText(duration)}).` };
  }
  if (end > duration + SECTION_SLACK_S) {
    return { field: "end", text: `The end (${lengthText(end)}) is after the video's end (${lengthText(duration)}).` };
  }
  if (end <= start) {
    return { field: "end", text: "The end must come after the start." };
  }
  if (end - start < MIN_PART_S) {
    return { field: "end", text: `This part is ${Math.round(end - start)} seconds long; the page needs a live-play ` +
      `shot of at least ${MIN_PART_S} seconds, so ask for a longer part.` };
  }
  if (end - start > linkBox.limit) {
    return { field: null, text: (!startText || !endText) ? "" :
      `This clip is ${clipLength(end - start)} long; the limit here is ${linkBox.limitText}.` };
  }
  return null;
}

// Run is on only for a looked-up video and a valid part; a problem shows beside its field.
function checkPart() {
  fieldError("start", "");
  fieldError("end", "");
  const ready = linkBox.details && !linkBox.details.error;
  const problem = ready ? partProblem() : null;
  if (problem && problem.text) {
    fieldError(problem.field || "end", problem.text);
  }
  byId("link-run").disabled = !ready || Boolean(problem);
}

function showFacts(details) {
  const facts = byId("link-facts");
  facts.hidden = false;
  const title = element("strong", "", details.title || "Untitled video");
  const length = details.length_text ? `${details.length_text} long. ` : "";
  const guide = details.within_limit ? "Leave the times empty to run the whole video, or pick a part." :
    `This video is ${details.length_text} long. Pick a part of up to ${details.limit_text} with Start and End.`;
  facts.replaceChildren(title, element("span", "", details.within_limit ? `${length}${guide}` : guide));
  for (const field of ["start", "end"]) {
    byId(field).required = !details.within_limit;
  }
}

async function lookUp() {
  const url = byId("link").value.trim();
  const asked = ++linkBox.asked;
  linkBox.details = null;
  byId("link-message").hidden = true;
  byId("link-facts").hidden = true;
  checkPart();
  if (!/^https?:\/\/\S+$/.test(url)) {
    return;
  }
  say("Looking the video up…", false, "link-message");
  const response = await fetch(`/api/link-details?url=${encodeURIComponent(url)}`);
  const answer = await response.json();
  if (asked !== linkBox.asked) {              // the link changed meanwhile: a newer look-up answers
    return;
  }
  byId("link-message").hidden = true;
  linkBox.details = answer;
  if (answer.title !== undefined) {
    showFacts(answer);
  }
  if (answer.error) {
    say(answer.error, true, "link-message");
  }
  checkPart();
}

function wireLinkBox(config) {
  linkBox.limit = config.max_seconds;
  linkBox.limitText = config.limit_text;
  byId("link-empty").hidden = false;
  byId("link-empty").textContent = `Leave both empty to run the whole video (up to ${config.limit_text}).`;
  if (config.mode === "hosted") {           // the note's facts differ on a server; its rules (colon, 6 s) do not
    byId("link-note").textContent = "Write the times as minutes:seconds with a colon, for example 2:10 to 2:40. " +
      `Only the part between the two times is downloaded (at least 6 seconds, at most ${config.limit_text}), to ` +
      "this app's server. A link is only for videos you have the right to use. The part and its results are " +
      `deleted ${config.keep_hours} hours after the run.`;
  }
  byId("link").addEventListener("input", () => {
    clearTimeout(linkBox.timer);
    linkBox.timer = setTimeout(lookUp, DETAILS_WAIT_MS);
  });
  for (const field of ["start", "end"]) {
    byId(field).addEventListener("input", checkPart);
  }
  byId("link-form").addEventListener("submit", sendLink);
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

// Session Q: the limits in short, as chips (their full lines are under "Limits").
function showChips(config) {
  byId("chip-length").textContent = `Up to ${config.limit_text}`;
  byId("chip-size").hidden = !config.max_mb;
  byId("chip-size").textContent = config.max_mb ? `Up to ${config.max_mb} MB` : "";
  byId("chip-privacy").hidden = !config.keep_hours;
  byId("chip-privacy").textContent = config.keep_hours ? `Deleted after ${config.keep_hours} hours` : "";
}

// Session Q: an ⓘ opens its explanation on hover and focus (style.css) and on a tap: a tap toggles it, and a tap
// anywhere else closes the open ones (as demo/app.js's wireTips).
function wireTips() {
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
  wireTips();
  const config = await (await fetch("/api/config")).json();
  appMode = config.mode;
  byId("limits").textContent = describeLimits(config);
  showChips(config);
  byId("link-form").hidden = !config.youtube;
  byId("link-note").hidden = !config.youtube;
  byId("privacy").hidden = !config.keep_hours;
  if (config.youtube) {
    wireLinkBox(config);
  }
  if (config.closed_for_today) {
    closeForToday(config.closed_message);
  } else {
    wireDrop();
  }
  const samples = await fetch("/samples/clips.json");
  const clips = samples.ok ? (await samples.json()).clips : [];
  showSamples(clips, await sampleMatches(clips));
  if (config.list_runs) {
    listRuns();
  }
}

init();
