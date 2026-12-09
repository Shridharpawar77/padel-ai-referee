"use strict";
// Thursday's review page (scripts/review_server.py serves it). Every key press is saved at once
// through POST /api/answer, and the page redraws itself from the saved answers, so a reload
// resumes exactly where the review stopped. Answer formats: src/padel/review/labels_from_answers.py.

const FPS = 30000 / 1001;                 // the source's exact frame rate; clips keep it
const SOURCE_W = 1920, SOURCE_H = 1080;   // answers are stored in source pixels
const PLAYBACK_RATE = 0.5;                // the brief: the rally clip plays at half speed
const BIG_STEP = 10;                      // Shift + arrow moves 10 frames
const PREVIEW_BEFORE = 45;                // contacts step: frames of lead-up played before each contact (1.5 s)
const CLASS_KEYS = {L: "live", R: "replay", C: "closeup", G: "graphic", O: "other"};
const TYPE_KEYS = {F: "floor", G: "glass", M: "mesh", R: "racket", P: "player", N: "net", O: "other"};
const IN_OUT_KEYS = {I: "in", U: "unclear", K: "out"};
const CHECK_KEYS = {Y: "yes", N: "no", U: "unclear"};
const SERVE_CHECKS = ["below_waist", "bounce_behind_line", "server_behind_line", "lands_in_box"];
const CHECK_TEXT = {
  below_waist: "Ball struck at or below the server's waist?",
  bounce_behind_line: "Server bounced the ball once behind the service line before the hit?",
  server_behind_line: "Server's feet behind the service line at the hit?",
  lands_in_box: "Serve's first bounce inside the diagonal service box (lines in)?",
};
const WINNER_KEYS = {N: "near", F: "far", U: "unclear"};
const REASON_KEYS = {"1": "double_bounce", "2": "wall_first", "3": "net", "4": "mesh_dead", "5": "out_of_court",
                     "6": "player_hit", "7": "double_fault", "8": "other", U: "unclear"};
const BALL_KEYS = {Y: "on_ball", N: "not_on_ball", H: "no_ball"};

const S = {plan: null, proposals: null, answers: {}, shots: {}, part: 1, p1: 0, p3: 0,
           saving: Promise.resolve(), clipShot: null, clipStart: 0, shownFrame: null, pendingSeek: null,
           ui: {}, uiKey: ""};

// ------------------------------------------------------------------ helpers

const $ = (id) => document.getElementById(id);
const pad = (n, width) => String(n).padStart(width, "0");
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
const kbd = (k) => `<kbd>${k}</kbd>`;

// The mapping the clips were cut for (padel.review.media.time_to_frame, tested there):
// clip frame i is shown from time i / FPS, so source frame = round(mediaTime * FPS) + clip start.
function timeToFrame(mediaTime, clipStart) { return Math.round(mediaTime * FPS) + clipStart; }
// Seek to the middle of a frame's display time, so rounding can never land on its neighbour.
function frameToTime(frame, clipStart) { return (frame - clipStart + 0.5) / FPS; }

function showError(text) { $("error").hidden = !text; $("error").textContent = text || ""; }

function save(key, value) {
  if (value === null) delete S.answers[key]; else S.answers[key] = JSON.parse(JSON.stringify(value));
  $("save-status").textContent = "saving…";
  $("save-status").className = "saving";
  const body = JSON.stringify({key, value});
  // Chain the requests so the server receives answers in the order they were given.
  S.saving = S.saving.then(() => fetch("/api/answer", {method: "POST", headers: {"Content-Type": "application/json"}, body})
    .then((r) => r.json())
    .then((result) => {
      $("save-status").textContent = result.ok ? "saved" : "saved (label file refused)";
      $("save-status").className = "";
      showError(result.ok ? "" : result.problems.join("\n"));
    })
    .catch((err) => showError(`NOT SAVED: ${err}. Is scripts/review_server.py still running?`)));
}

// ------------------------------------------------------------------ part 1: shots

function shotAnswer(id) { return S.answers[`shot:${id}`] || {class: null, missed_cuts: 0, false_cut: false}; }

function firstUnansweredShot() {
  const i = S.plan.part1_shots.findIndex((id) => !shotAnswer(id).class);
  return i < 0 ? S.plan.part1_shots.length - 1 : i;
}

function renderPart1() {
  const id = S.plan.part1_shots[S.p1], shot = S.shots[id], a = shotAnswer(id);
  const seconds = ((shot.end_frame - shot.start_frame) / FPS).toFixed(1);
  $("p1-title").textContent = `Shot ${id} (${S.p1 + 1} of ${S.plan.part1_shots.length}) · ${shot.split} · ` +
    `frames ${shot.start_frame}-${shot.end_frame - 1} · ${seconds} s`;
  $("p1-thumbs").innerHTML = [0, 1, 2].map((k) => `<img src="/media/thumbs/shot_${pad(id, 3)}_${k}.jpg" alt="">`).join("");
  const p = shot.p_live == null ? "" : ` (p_live ${shot.p_live})`;
  $("p1-info").innerHTML = `Pre-label: <span class="big">${shot.prelabel || "none"}</span>${p} · ` +
    `your answer: <span class="big">${a.class || "—"}</span> · missed cuts: ${a.missed_cuts} · false cut: ${a.false_cut ? "yes" : "no"}`;
  $("keys").innerHTML = `${kbd("Y")} pre-label right · ${kbd("L")} live ${kbd("R")} replay ${kbd("C")} close-up ` +
    `${kbd("G")} graphic ${kbd("O")} other · ${kbd("X")} add a missed cut · ${kbd("M")} false cut (toggle) · ` +
    `${kbd("←")}/${kbd("→")} previous/next shot`;
}

function keyPart1(k) {
  const id = S.plan.part1_shots[S.p1], a = shotAnswer(id), n = S.plan.part1_shots.length;
  const cls = k === "Y" ? S.shots[id].prelabel : CLASS_KEYS[k];
  if (cls) { save(`shot:${id}`, {...a, class: cls}); S.p1 = Math.min(S.p1 + 1, n - 1); }
  else if (k === "X") save(`shot:${id}`, {...a, missed_cuts: a.missed_cuts + 1});
  else if (k === "M") save(`shot:${id}`, {...a, false_cut: !a.false_cut});
  else if (k === "ArrowLeft" || k === "Backspace") S.p1 = Math.max(S.p1 - 1, 0);
  else if (k === "ArrowRight") S.p1 = Math.min(S.p1 + 1, n - 1);
  else return false;
}

// ------------------------------------------------------------------ part 2: which rally

function isLive(id) { return shotAnswer(id).class === "live"; }
function rallyAnswer(id) { return S.answers[`rally:${id}`] || {status: "open", contacts: {}, added: []}; }
function poolEntry(id) { return S.proposals.pool[String(id)] || {contacts: [], rally: null, track: [], H: null}; }

// The plan's merged order, keeping shots confirmed live in Part 1 and not skipped, up to each split's quota.
function rallyQueue() {
  const used = {dev: 0, eval: 0}, queue = [];
  for (const item of S.plan.part2_order) {
    if (!isLive(item.shot_id) || rallyAnswer(item.shot_id).status === "skipped") continue;
    if (used[item.split] >= S.plan.quota[item.split]) continue;
    used[item.split] += 1;
    queue.push(item);
  }
  return queue;
}

function currentRally() {
  const queue = rallyQueue();
  const index = queue.findIndex((item) => rallyAnswer(item.shot_id).status !== "done");
  return index < 0 ? null : {...queue[index], index, total: queue.length};
}

function serveDone(a) { return a.serve && (a.serve.none || Object.keys(a.serve.checks || {}).length === SERVE_CHECKS.length); }

function stageOf(a) {
  if (!a.contacts_done) return "contacts";
  if (!a.misses_done) return "misses";
  if (!serveDone(a)) return "serve";
  if (a.start_frame == null) return "start";
  if (a.end_frame == null) return "end";
  if (!a.winner) return "winner";
  if (!a.end_reason) return "reason";
  return "done";
}

function resultType(c, v) { return v.verdict === "yes" ? c.type : v.verdict; }

function nextProposal(a, entry) {
  return entry.contacts.find((c) => {
    const v = a.contacts[c.id];
    return !v || (resultType(c, v) === "floor" && !v.in_out);
  });
}

function saveRally(id, a) { save(`rally:${id}`, a); }

// ------------------------------------------------------------------ part 2: video

function loadClip(shotId) {
  const video = $("video");
  if (S.clipShot === shotId) return;
  S.clipShot = shotId;
  S.clipStart = S.shots[shotId].start_frame;
  S.shownFrame = null;
  video.src = `/media/clips/shot_${pad(shotId, 3)}.mp4`;
  video.playbackRate = PLAYBACK_RATE;
  video.defaultPlaybackRate = PLAYBACK_RATE;
}

function seekFrame(frame) {
  const shot = S.shots[S.clipShot];
  const target = clamp(frame, shot.start_frame, shot.end_frame - 1);
  const video = $("video");
  video.pause();
  video.currentTime = frameToTime(target, S.clipStart);
  S.pendingSeek = target;
}

// The frame answers refer to: the one asked for while a seek is on its way, else the one on screen.
function currentFrame() { return S.pendingSeek != null ? S.pendingSeek : S.shownFrame; }

function onVideoFrame(now, metadata) {
  S.shownFrame = timeToFrame(metadata.mediaTime, S.clipStart);
  if (S.shownFrame === S.pendingSeek || !$("video").paused) S.pendingSeek = null;
  stopPreview();
  drawReadout();
  $("video").requestVideoFrameCallback(onVideoFrame);
}

// Contacts step: play the lead-up at half speed and stop on the contact, so its flight is seen before answering.
function playPreview(c) {
  const video = $("video"), shot = S.shots[S.clipShot], clip = S.clipShot;
  if (video.readyState < 1) {             // the clip is still loading: start once it can seek
    video.addEventListener("loadedmetadata", () => {
      if (S.clipShot === clip && S.ui.previewId === c.id) playPreview(c);
    }, {once: true});
    return;
  }
  const stop = Math.min(c.frame, shot.end_frame - 1), from = Math.max(shot.start_frame, stop - PREVIEW_BEFORE);
  S.ui.preview = null;
  if (stop - from < 3) return seekFrame(stop);
  S.ui.preview = {from, stop, running: false};
  video.currentTime = frameToTime(from, S.clipStart);
  S.pendingSeek = from;
  video.play().catch((err) => {
    if (err.name !== "AbortError" && S.ui.preview && S.ui.preview.stop === stop) { S.ui.preview = null; seekFrame(stop); }
  });
}

// On every new video frame: once the lead-up has played, pause exactly on the contact.
function stopPreview() {
  const p = S.ui.preview;
  if (!p || $("video").paused) return;
  if (S.shownFrame >= p.from && S.shownFrame < p.stop - 1) p.running = true;
  else if (p.running && S.shownFrame >= p.stop - 1) { S.ui.preview = null; seekFrame(p.stop); }
}

function drawReadout() {
  const shot = S.shots[S.clipShot];
  if (!shot) return;
  const frame = currentFrame();
  const mismatch = S.pendingSeek != null && S.shownFrame != null && S.shownFrame !== S.pendingSeek;
  const contact = S.ui.contactFrame, gap = frame == null || contact == null ? null : contact - frame;
  const where = gap == null ? "" : gap === 0 ? " · ON THE CONTACT" :
    ` · contact at frame ${contact}, ${Math.abs(gap)} frame${Math.abs(gap) === 1 ? "" : "s"} ${gap > 0 ? "ahead" : "earlier"}`;
  $("frame-readout").textContent = `frame ${frame}${mismatch ? ` (screen still shows ${S.shownFrame})` : ""}${where}   (shot ${shot.start_frame}-${shot.end_frame - 1}, ` +
    `${$("video").paused ? "paused" : "playing at 0.5x"})`;
  const span = shot.end_frame - shot.start_frame;
  $("playhead").style.left = `${(100 * (frame - shot.start_frame)) / span}%`;
  drawOverlay();
}

function drawTimeline(a, entry) {
  const shot = S.shots[S.clipShot], span = shot.end_frame - shot.start_frame;
  const ticks = entry.contacts.map((c) => {
    const v = a.contacts[c.id];
    const kind = !v ? "open" : v.verdict === "not_contact" ? "rejected" : "confirmed";
    return [c.frame, kind];
  }).concat((a.added || []).map((m) => [m.frame, "added"]));
  $("timeline").innerHTML = ticks.map(([f, kind]) =>
    `<div class="tick ${kind}" style="left:${(100 * (f - shot.start_frame)) / span}%"></div>`).join("") +
    '<div id="playhead"></div>';
}

// The serve position, an added miss being placed, or the Part 3 tracked ball, drawn over the picture.
function drawOverlay() {
  const canvas = $("video-overlay"), video = $("video");
  canvas.width = video.clientWidth;
  canvas.height = video.clientHeight;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const point = S.ui.marker;
  if (!point) return;
  ctx.strokeStyle = "#ff0";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.arc((point[0] / SOURCE_W) * canvas.width, (point[1] / SOURCE_H) * canvas.height, 12, 0, 2 * Math.PI);
  ctx.stroke();
}

function clickToSource(event, element) {
  const rect = element.getBoundingClientRect();
  return [((event.clientX - rect.left) / rect.width) * SOURCE_W, ((event.clientY - rect.top) / rect.height) * SOURCE_H];
}

function trackedAt(entry, frame) {
  const hit = entry.track.find((p) => p[0] === frame);
  return hit ? [hit[1], hit[2]] : null;
}

// Court side of a clicked point through the shot's homography (image px -> court m); net at y = 10 m.
function sideOf(point, H) {
  if (!H) return point[1] > SOURCE_H / 2 ? "near" : "far";
  const w = H[2][0] * point[0] + H[2][1] * point[1] + H[2][2];
  const y = (H[1][0] * point[0] + H[1][1] * point[1] + H[1][2]) / w;
  return y < 10 ? "near" : "far";
}

// ------------------------------------------------------------------ part 2: stages

function enterStage(rally, a, entry, stage) {
  const key = `${rally.shot_id}:${stage}`;
  if (S.uiKey === key) return;
  S.uiKey = key;
  S.ui = {};
  if (stage === "contacts") return;
  loadClip(rally.shot_id);
  S.pendingSeek = null;
  const proposal = entry.rally || {};
  if (stage === "misses") seekFrame(proposal.start_frame ?? S.shots[rally.shot_id].start_frame);
  if (stage === "serve") {
    const frame = a.serve?.hit_frame ?? proposal.serve?.frame ?? proposal.start_frame ?? S.shots[rally.shot_id].start_frame;
    S.ui.hit = frame;
    S.ui.marker = a.serve?.hit_frame != null ? [a.serve.x, a.serve.y] : (trackedAt(entry, frame) || proposal.serve?.ball_px || null);
    seekFrame(frame);
  }
  if (stage === "start") seekFrame(proposal.start_frame ?? (entry.track[0] ? entry.track[0][0] : S.shots[rally.shot_id].start_frame));
  if (stage === "end") {
    S.ui.cut = proposal.cut_before_end ?? false;
    seekFrame(proposal.end_frame != null ? proposal.end_frame - 1 : S.shots[rally.shot_id].end_frame - 1);
  }
}

function renderPart2() {
  const rally = currentRally();
  $("p2-contact").hidden = true;
  $("p2-video-box").hidden = true;
  if (!rally) {
    const pending = S.plan.part2_order.filter((item) => !shotAnswer(item.shot_id).class).length;
    $("p2-title").textContent = "Part 2 done" + (pending ? ` (but ${pending} pool shots are not labelled in Part 1 yet)` : "");
    $("p2-question").textContent = `All ${rallyQueue().length} rallies reviewed. Part 3 is optional.`;
    $("keys").innerHTML = "";
    return;
  }
  const a = rallyAnswer(rally.shot_id), entry = poolEntry(rally.shot_id), stage = stageOf(a);
  enterStage(rally, a, entry, stage);
  $("p2-title").textContent = `Rally ${rally.index + 1} of ${rally.total} · shot ${rally.shot_id} · ${rally.split} · step: ${stage}`;
  if (stage === "contacts") return renderContacts(rally, a, entry);
  $("p2-video-box").hidden = false;
  drawTimeline(a, entry);
  drawReadout();
  renderVideoStage(stage, a, entry);
}

// Each contact opens on the video: the lead-up plays at half speed and stops on the contact (yellow ring).
// V swaps to the three pictures for this contact; the next contact opens on the video again.
function renderContacts(rally, a, entry) {
  const c = nextProposal(a, entry);
  if (!c) { saveRally(rally.shot_id, {...a, contacts_done: true}); return renderPart2(); }
  if (S.ui.previewId !== c.id) { S.ui.previewId = c.id; S.ui.view = "video"; S.ui.previewDue = true; }
  const video = S.ui.view === "video";
  $("p2-contact").hidden = false;
  $("p2-crops").hidden = video;
  const position = entry.contacts.indexOf(c) + 1, dir = `/media/crops/shot_${pad(rally.shot_id, 3)}`;
  if (!video) $("p2-crops").innerHTML = ["2 frames before", "at the contact", "2 frames after"].map((label, k) =>
    `<figure><img src="${dir}/c${pad(c.id, 3)}_${k}.jpg" alt=""><figcaption>${label}</figcaption></figure>`).join("");
  const lean = c.type === "floor" && c.p_in != null ? ` · leans <b>${c.p_in >= 0.5 ? "in" : "out"}</b> (P(in) ${c.p_in})` : "";
  const slot = c.player_slot ? ` · player ${c.player_slot}` : "";
  const notes = c.notes.length ? ` · <span class="dim">${c.notes.join("; ")}</span>` : "";
  const guess = `Contact ${position} of ${entry.contacts.length}, frame ${c.frame}: guess ` +
    `<span class="big">${c.type}</span> (${c.side})${lean}${slot}${notes}`;
  const v = a.contacts[c.id];
  const question = v ? `Floor contact: ${kbd("I")} in · ${kbd("U")} unclear · ${kbd("K")} out` : "Is the guess right?";
  const answerKeys = v ? `${kbd("I")} ${kbd("U")} ${kbd("K")}` :
    `${kbd("Y")} guess right · ${kbd("F")} floor ${kbd("G")} glass ${kbd("M")} mesh ${kbd("R")} racket ` +
    `${kbd("P")} player ${kbd("N")} net ${kbd("O")} can't tell · ${kbd("X")} not a contact`;
  const viewKeys = video ? `${kbd("Space")} replay ${kbd("←")}${kbd("→")} frame ${kbd("V")} pictures` : `${kbd("V")} video`;
  $("p2-guess").innerHTML = video ? `${guess}<br>${question}` : guess;
  $("p2-question").innerHTML = video ? "" : question;
  $("keys").innerHTML = `${answerKeys} · ${viewKeys} · ${kbd("Backspace")} undo · ${kbd("Z")} not a point (skip rally)`;
  $("p2-video-box").hidden = !video;
  if (!video) return;
  loadClip(rally.shot_id);
  S.ui.marker = c.ball_px || null;
  S.ui.contactFrame = c.frame;
  drawTimeline(a, entry);
  if (S.ui.previewDue) { S.ui.previewDue = false; playPreview(c); }
  drawReadout();
}

function renderVideoStage(stage, a, entry) {
  const nav = `${kbd("Space")} play/pause · ${kbd("←")}/${kbd("→")} ±1 frame (${kbd("Shift")} ±${BIG_STEP})`;
  // A finished rally reopened for the missed-bounce pass keeps its answers: Backspace only removes an added bounce.
  const undo = a.end_reason ? `${kbd("Backspace")} remove the last added bounce` : `${kbd("Backspace")} undo · ${kbd("Z")} not a point`;
  if (stage === "misses") {
    S.ui.marker = S.ui.add ? S.ui.add.point || null : null;
    const step = S.ui.add ? S.ui.add.step : null;
    $("p2-question").innerHTML = step === "click" ? "Click the ball on the video." :
      step === "type" ? "Type of the added contact?" : step === "inout" ? `In or out? ${kbd("I")} ${kbd("U")} ${kbd("K")}` :
      `${a.end_reason ? "Second look: play the rally and add every bounce that has no green tick on the timeline. " : "Any missed contacts? "}` +
      `Pause on one and press ${kbd("A")}. ${(a.added || []).length} added so far. ${kbd("Enter")} when none are left.`;
    $("keys").innerHTML = step === "type" ? `${kbd("F")} ${kbd("G")} ${kbd("M")} ${kbd("R")} ${kbd("P")} ${kbd("N")} ${kbd("O")} · ${kbd("Esc")} cancel` :
      `${nav} · ${kbd("A")} add a missed contact here · ${kbd("Enter")} done · ${kbd("Esc")} cancel · ${undo}`;
  } else if (stage === "serve") {
    const checks = a.serve?.checks || {}, next = SERVE_CHECKS.find((name) => !(name in checks));
    const hit = a.serve?.hit_frame ?? currentFrame();
    if (a.serve?.hit_frame == null && S.ui.clickedFrame !== hit) S.ui.marker = serveBallGuess(entry, hit);
    $("p2-question").innerHTML = `Serve hit at frame <b>${hit}</b>${a.serve?.hit_frame != null ? " (fixed)" :
      " (proposed: move it with the arrows; click the ball if the ring is not on it)"}.<br>` +
      `Check ${SERVE_CHECKS.indexOf(next) + 1} of 4: <span class="big">${CHECK_TEXT[next]}</span>`;
    $("keys").innerHTML = `${kbd("Y")} yes ${kbd("N")} no ${kbd("U")} unclear · ${kbd("S")} no serve visible · ${nav} · ${undo}`;
  } else if (stage === "start") {
    $("p2-question").innerHTML = `No serve: put the frame on the <b>first live frame of the rally</b>, then ${kbd("Enter")}.`;
    $("keys").innerHTML = `${nav} · ${kbd("Enter")} confirm start · ${undo}`;
  } else if (stage === "end") {
    $("p2-question").innerHTML = `Put the frame on the <b>contact that ends the point</b> (or the last frame before the cut), ` +
      `then ${kbd("Enter")}. Cut away before the point ends: <span class="big">${S.ui.cut ? "yes" : "no"}</span> (${kbd("C")} toggles).`;
    $("keys").innerHTML = `${nav} · ${kbd("C")} cut before end · ${kbd("Enter")} confirm end · ${undo}`;
  } else if (stage === "winner") {
    $("p2-question").innerHTML = "Who won the point?";
    $("keys").innerHTML = `${kbd("N")} near ${kbd("F")} far ${kbd("U")} unclear · ${undo}`;
  } else if (stage === "reason") {
    $("p2-question").innerHTML = "Why did the point end?";
    $("keys").innerHTML = `${kbd("1")} double bounce ${kbd("2")} wall first ${kbd("3")} net ${kbd("4")} mesh dead ` +
      `${kbd("5")} out of court ${kbd("6")} player hit ${kbd("7")} double fault ${kbd("8")} other ${kbd("U")} unclear · ${undo}`;
  }
}

// ------------------------------------------------------------------ part 2: keys

function keyPart2(k, e) {
  const rally = currentRally();
  if (!rally) return false;
  const id = rally.shot_id, a = rallyAnswer(id), entry = poolEntry(id), stage = stageOf(a);
  if (k === "Z" && !(stage === "misses" && (S.ui.add || a.end_reason))) { saveRally(id, {...a, status: "skipped"}); return; }
  if (stage === "contacts") return contactViewKey(k, e, a, entry) || keyContacts(id, a, entry, k);
  if (videoKey(k, e)) return;
  if (stage === "misses") return keyMisses(id, a, entry, k);
  if (stage === "serve") return keyServe(id, a, entry, k);
  if (k === "Backspace") return undoStage(id, a);
  if (stage === "start" && k === "Enter") return saveRally(id, {...a, start_frame: currentFrame()});
  if (stage === "end" && k === "C") { S.ui.cut = !S.ui.cut; return; }
  if (stage === "end" && k === "Enter") return confirmEnd(id, a);
  if (stage === "winner" && WINNER_KEYS[k]) return saveRally(id, {...a, winner: WINNER_KEYS[k]});
  if (stage === "reason" && REASON_KEYS[k]) return saveRally(id, {...a, end_reason: REASON_KEYS[k], status: "done"});
  return false;
}

// Contacts step, the picture keys: V swaps video and pictures; on the video, Space replays the lead-up
// (or pauses it) and the arrows step frame by frame (Shift: 10 frames).
function contactViewKey(k, e, a, entry) {
  const c = nextProposal(a, entry);
  if (!c) return false;
  if (k === "V") {
    S.ui.view = S.ui.view === "video" ? "pictures" : "video";
    S.ui.preview = null;
    if (S.ui.view === "pictures") $("video").pause(); else seekFrame(c.frame);
    return true;
  }
  if (S.ui.view !== "video") return false;
  if (k === " ") {
    if ($("video").paused) playPreview(c); else { S.ui.preview = null; $("video").pause(); }
    return true;
  }
  if (k === "ArrowLeft" || k === "ArrowRight") { S.ui.preview = null; return videoKey(k, e); }
  return false;
}

function keyContacts(id, a, entry, k) {
  const c = nextProposal(a, entry);
  if (k === "Backspace") return undoContact(id, a, entry);
  if (!c) return false;
  const v = a.contacts[c.id];
  if (v && IN_OUT_KEYS[k]) return saveRally(id, {...a, contacts: {...a.contacts, [c.id]: {...v, in_out: IN_OUT_KEYS[k]}}});
  if (v) return false;
  const verdict = k === "Y" ? "yes" : k === "X" ? "not_contact" : TYPE_KEYS[k];
  if (!verdict) return false;
  saveRally(id, {...a, contacts: {...a.contacts, [c.id]: {verdict}}});
}

function undoContact(id, a, entry) {
  const answered = entry.contacts.filter((c) => a.contacts[c.id]);
  if (!answered.length) return;
  const last = answered[answered.length - 1], contacts = {...a.contacts};
  delete contacts[last.id];
  saveRally(id, {...a, contacts});
}

function videoKey(k, e) {
  const video = $("video");
  if (k === " ") { S.pendingSeek = null; if (video.paused) video.play(); else video.pause(); return true; }
  if (k === "ArrowLeft" || k === "ArrowRight") {
    const step = (k === "ArrowLeft" ? -1 : 1) * (e.shiftKey ? BIG_STEP : 1);
    seekFrame(currentFrame() + step);
    return true;
  }
  return false;
}

function keyMisses(id, a, entry, k) {
  const add = S.ui.add;
  if (k === "Escape") { S.ui.add = null; return; }
  if (!add) {
    if (k === "A") { $("video").pause(); S.ui.add = {frame: currentFrame(), step: "click"}; return; }
    if (k === "Enter") return saveRally(id, {...a, misses_done: true, ...(a.end_reason ? {status: "done"} : {})});
    if (k === "Backspace" && (a.added || []).length) return saveRally(id, {...a, added: a.added.slice(0, -1)});
    if (k === "Backspace") return a.end_reason ? false : undoContact(id, {...a, contacts_done: false}, entry);
    return false;
  }
  if (add.step === "type" && TYPE_KEYS[k]) {
    add.type = TYPE_KEYS[k];
    if (add.type === "floor") { add.step = "inout"; return; }
    return commitMiss(id, a, entry, null);
  }
  if (add.step === "inout" && IN_OUT_KEYS[k]) return commitMiss(id, a, entry, IN_OUT_KEYS[k]);
  return false;
}

function commitMiss(id, a, entry, inOut) {
  const add = S.ui.add, side = add.type === "net" ? null : sideOf(add.point, entry.H);
  const miss = {frame: add.frame, x: add.point[0], y: add.point[1], type: add.type, side};
  if (inOut) miss.in_out = inOut;
  S.ui.add = null;
  saveRally(id, {...a, added: [...(a.added || []), miss]});
}

// Where the ball is at a candidate serve frame: the track, or the proposal's own position on its frame.
function serveBallGuess(entry, frame) {
  const proposed = entry.rally?.serve;
  return trackedAt(entry, frame) || (proposed && proposed.frame === frame ? proposed.ball_px : null);
}

function keyServe(id, a, entry, k) {
  if (k === "S") return saveRally(id, {...a, serve: {none: true}});
  if (k === "Backspace") {
    const checks = {...(a.serve?.checks || {})}, answered = SERVE_CHECKS.filter((n) => n in checks);
    if (!answered.length) return saveRally(id, {...a, serve: null, misses_done: false});
    delete checks[answered[answered.length - 1]];
    return saveRally(id, {...a, serve: answered.length > 1 ? {...a.serve, checks} : null});
  }
  if (!CHECK_KEYS[k]) return false;
  const serve = a.serve?.hit_frame != null ? {...a.serve} : {hit_frame: currentFrame(), checks: {}};
  if (a.serve?.hit_frame == null) {
    const point = S.ui.marker || trackedAt(entry, serve.hit_frame);
    if (!point) { showError("Click the ball at the serve hit first: there is no tracked ball at this frame."); return; }
    [serve.x, serve.y] = point;
  }
  const next = SERVE_CHECKS.find((name) => !(name in serve.checks));
  serve.checks = {...serve.checks, [next]: CHECK_KEYS[k]};
  const done = Object.keys(serve.checks).length === SERVE_CHECKS.length;
  saveRally(id, done ? {...a, serve, start_frame: serve.hit_frame} : {...a, serve});
}

function confirmEnd(id, a) {
  const frame = currentFrame(), start = a.start_frame;
  if (frame < start) { showError(`The end (frame ${frame}) is before the start (frame ${start}).`); return; }
  saveRally(id, {...a, end_frame: frame + 1, cut_before_end: S.ui.cut});
}

// Backspace after the serve: clear the latest answered step, newest first.
function undoStage(id, a) {
  const b = {...a};
  if (b.end_reason) { delete b.end_reason; b.status = "open"; }
  else if (b.winner) delete b.winner;
  else if (b.end_frame != null) { delete b.end_frame; delete b.cut_before_end; }
  else if (b.serve && b.serve.none && b.start_frame != null) delete b.start_frame;
  else if (b.serve) { b.serve = null; delete b.start_frame; }
  saveRally(id, b);
}

function videoClick(event) {
  const rally = currentRally();
  if (S.part !== 2 || !rally) return;
  const a = rallyAnswer(rally.shot_id), stage = stageOf(a), point = clickToSource(event, $("video"));
  if (stage === "misses" && S.ui.add && S.ui.add.step === "click") { S.ui.add.point = point; S.ui.add.step = "type"; }
  else if (stage === "serve" && a.serve?.hit_frame == null) { S.ui.marker = point; S.ui.clickedFrame = currentFrame(); }
  render();
}

// ------------------------------------------------------------------ part 3: ball

function firstUnansweredBall() {
  const i = S.proposals.part3.findIndex((row) => !S.answers[`ball:${row.frame}`]);
  return i < 0 ? S.proposals.part3.length - 1 : i;
}

// Part 3 shows each frame in motion first: the 1.5 s before it play from its shot's clip at half speed
// (dashed ring: where the track puts the ball on the frame to judge), then the full-size still of that
// frame replaces the video for the answer and the click. Shots without a clip show the still only.
function hasClip(shotId) { return Boolean(S.proposals.pool[String(shotId)]); }

function p3Video() {
  let video = $("p3-video");
  if (video) return video;
  video = document.createElement("video");
  video.id = "p3-video";
  video.muted = true;
  video.playsInline = true;
  video.preload = "auto";
  video.hidden = true;
  $("p3-image").before(video);
  video.addEventListener("error", () => { if (S.p3preview) { S.p3preview = null; showStill(); } });
  video.requestVideoFrameCallback(onP3Frame);
  return video;
}

// On every new frame of the Part 3 video: once the lead-up has played, swap to the still of the frame.
function onP3Frame(now, metadata) {
  const video = $("p3-video"), p = S.p3preview, shown = timeToFrame(metadata.mediaTime, S.p3start);
  if (p && p.from != null && !video.paused) {
    if (shown >= p.from && shown < p.stop - 1) p.running = true;
    else if (p.running && shown >= p.stop - 1) { S.p3preview = null; showStill(); }
  }
  if (S.part === 3 && !video.hidden) drawP3Overlay(S.proposals.part3[S.p3]);   // the video's size can change as it loads
  video.requestVideoFrameCallback(onP3Frame);
}

function playP3(row) {
  const shot = S.shots[row.shot_id];
  if (!shot || !hasClip(row.shot_id)) { S.p3preview = null; return; }
  const from = Math.max(shot.start_frame, row.frame - PREVIEW_BEFORE), stop = row.frame;
  if (stop - from < 3) { S.p3preview = null; return; }
  const video = p3Video();
  S.p3preview = {frame: row.frame, from, stop, running: false};
  if (S.p3clip !== row.shot_id) {
    S.p3clip = row.shot_id;
    S.p3start = shot.start_frame;
    video.src = `/media/clips/shot_${pad(row.shot_id, 3)}.mp4`;
    video.playbackRate = PLAYBACK_RATE;
    video.defaultPlaybackRate = PLAYBACK_RATE;
  }
  video.hidden = false;
  $("p3-image").hidden = true;
  const go = () => {
    if (!S.p3preview || S.p3preview.frame !== row.frame) return;
    video.currentTime = frameToTime(from, S.p3start);
    video.play().catch((err) => {
      if (err.name !== "AbortError" && S.p3preview && S.p3preview.frame === row.frame) { S.p3preview = null; showStill(); }
    });
  };
  if (video.readyState < 1) video.addEventListener("loadedmetadata", go, {once: true}); else go();
}

function showStill() {
  const video = $("p3-video");
  if (video) { video.pause(); video.hidden = true; }
  $("p3-image").hidden = false;
  render();
}

function drawP3Overlay(row) {
  const video = $("p3-video"), moving = Boolean(video && !video.hidden);
  const shown = moving ? video : $("p3-image"), canvas = $("p3-overlay");
  canvas.width = canvas.clientWidth || shown.clientWidth;     // the canvas covers whichever picture is shown
  canvas.height = canvas.clientHeight || shown.clientHeight;
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (!row.tracked_px) return;
  ctx.strokeStyle = "#0f0";
  ctx.lineWidth = 2;
  if (moving) ctx.setLineDash([6, 5]);
  ctx.beginPath();
  ctx.arc((row.tracked_px[0] / SOURCE_W) * canvas.width, (row.tracked_px[1] / SOURCE_H) * canvas.height, 14, 0, 2 * Math.PI);
  ctx.stroke();
}

function renderPart3() {
  const rows = S.proposals.part3;
  if (!rows.length) { $("p3-title").textContent = "No Part 3 frames in the plan."; return; }
  const row = rows[S.p3], answer = S.answers[`ball:${row.frame}`];
  $("p3-title").textContent = `Frame ${row.frame} (${S.p3 + 1} of ${rows.length}) · shot ${row.shot_id}`;
  const image = $("p3-image");
  const src = `/media/frames/f${pad(row.frame, 6)}.jpg`;
  if (!image.src.endsWith(src)) image.src = src;
  if (S.p3seen !== row.frame) { S.p3seen = row.frame; playP3(row); }
  drawP3Overlay(row);
  const motion = S.p3preview ? `<span class="dim">Playing the 1.5 s before this frame…</span> ` :
    hasClip(row.shot_id) ? "" : `<span class="dim">No video for this shot, so the still only.</span> `;
  const shown = row.tracked_px ? "Is the green ring on the ball?" : "No tracked ball in this frame.";
  $("p3-question").innerHTML = S.ui.ballClick ? "Click the ball." :
    `${motion}${shown} Your answer: <span class="big">${answer ? answer.answer : "—"}</span>`;
  $("keys").innerHTML = `${row.tracked_px ? `${kbd("Y")} on the ball ${kbd("N")} not on it · ` : ""}${kbd("V")} ball visible ` +
    `elsewhere (then click it) · ${kbd("H")} no ball visible · ${kbd("Space")} replay · ${kbd("←")}/${kbd("→")} previous/next`;
}

function keyPart3(k) {
  const rows = S.proposals.part3, row = rows[S.p3];
  if (!row) return false;
  if (k === " ") {
    if (S.p3preview) { S.p3preview = null; showStill(); } else playP3(row);
    return;
  }
  const answer = BALL_KEYS[k];
  if (answer && (answer === "no_ball" || row.tracked_px)) {
    save(`ball:${row.frame}`, {answer});
    S.p3 = Math.min(S.p3 + 1, rows.length - 1);
  } else if (k === "V") {
    S.ui.ballClick = true;
    if (S.p3preview) { S.p3preview = null; showStill(); }     // the click goes on the still
  }
  else if (k === "ArrowLeft" || k === "Backspace") S.p3 = Math.max(S.p3 - 1, 0);
  else if (k === "ArrowRight") S.p3 = Math.min(S.p3 + 1, rows.length - 1);
  else return false;
}

function imageClick(event) {
  if (S.part !== 3 || !S.ui.ballClick) return;
  const row = S.proposals.part3[S.p3], [x, y] = clickToSource(event, $("p3-image"));
  S.ui.ballClick = false;
  save(`ball:${row.frame}`, {answer: "elsewhere", x, y});
  S.p3 = Math.min(S.p3 + 1, S.proposals.part3.length - 1);
  render();
}

// ------------------------------------------------------------------ page

function progressText() {
  const shotsDone = S.plan.part1_shots.filter((id) => shotAnswer(id).class).length;
  const rallies = rallyQueue(), done = rallies.filter((item) => rallyAnswer(item.shot_id).status === "done").length;
  const balls = S.proposals.part3.filter((row) => S.answers[`ball:${row.frame}`]).length;
  return `Part 1: ${shotsDone}/${S.plan.part1_shots.length} shots · Part 2: ${done}/${rallies.length} rallies ` +
    `(target ${S.plan.quota.eval} eval + ${S.plan.quota.dev} dev) · Part 3: ${balls}/${S.proposals.part3.length}`;
}

function render() {
  for (const part of [1, 2, 3]) $(`part${part}`).hidden = S.part !== part;
  if (S.part !== 3 && $("p3-video")) {       // leaving Part 3: stop its video; coming back replays the frame
    $("p3-video").pause();
    S.p3preview = null;
    S.p3seen = null;
  }
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("active", Number(b.dataset.part) === S.part));
  $("progress").textContent = progressText();
  if (S.part === 1) renderPart1();
  else if (S.part === 2) renderPart2();
  else renderPart3();
}

function onKey(e) {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const k = e.key.length === 1 ? e.key.toUpperCase() : e.key;
  const handled = S.part === 1 ? keyPart1(k) : S.part === 2 ? keyPart2(k, e) : keyPart3(k);
  if (handled !== false) e.preventDefault();      // stops Space from scrolling the page
  render();
}

async function start() {
  const state = await (await fetch("/api/state")).json();
  Object.assign(S, {plan: state.plan, proposals: state.proposals, answers: state.answers});
  for (const shot of S.proposals.shots) S.shots[shot.shot_id] = shot;
  S.p1 = firstUnansweredShot();
  S.p3 = firstUnansweredBall();
  const part1Done = S.plan.part1_shots.every((id) => shotAnswer(id).class);
  S.part = part1Done ? 2 : 1;
  $("save-status").textContent = "ready";
  document.querySelectorAll("nav button").forEach((b) => b.addEventListener("click", () => {
    S.part = Number(b.dataset.part); b.blur(); render();
  }));
  document.addEventListener("keydown", onKey);
  $("video").addEventListener("click", videoClick);
  $("video").addEventListener("pause", drawReadout);
  $("video").addEventListener("play", drawReadout);
  $("video").requestVideoFrameCallback(onVideoFrame);
  $("p3-image").addEventListener("click", imageClick);
  $("p3-image").addEventListener("load", render);
  window.addEventListener("resize", render);
  render();
}

start().catch((err) => showError(`Could not load the review state: ${err}`));
