// Runs src/demo/app.js in node with a minimal fake DOM, on the real src/demo/data files, and checks that:
// - every clip loads, the event table gets one row per event row, and the frame readout is right;
// - a presented video frame at a contact draws that contact's badge (session P: in the event list's plain words);
// - clicking a row seeks to the middle of its frame, and the "seeked" frame is that frame;
// - an events file with status "pending" shows the "Calls pending" banner;
// - session I's 3D view: its broadcast camera puts the court's near corners where the frame's court fit does,
//   and every preset draws.
// Run by src/tests/test_demo_page.py (needs node; no browser, so nothing here checks how the page looks).
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const assert = require("assert");

const DEMO = path.join(__dirname, "..", "..", "demo");
const drawnText = [];
const drawnArcs = [];
const elements = {};
let pendingEvents = false;

function context2d() {
  const noop = () => {};
  return {
    clearRect: noop, beginPath: noop, moveTo: noop, lineTo: noop, stroke: noop, closePath: noop,
    arc(x, y, radius) { drawnArcs.push([x, y, radius]); },   // session O: the raw detections' check reads these
    fill: noop, fillRect: noop, strokeRect: noop, setLineDash: noop,
    fillText(text) { drawnText.push(text); },
    measureText(text) { return { width: 12 * String(text).length }; },
  };
}

function makeElement(tag, id = null) {
  const el = {
    tag, id, hidden: false, textContent: "", className: "", value: "", checked: true, src: "", max: "",
    style: {}, dataset: {}, children: [], listeners: {}, width: 0, height: 0,
    paused: true, playbackRate: 1, frameCallbacks: [], _time: 0, tagName: tag.toUpperCase(),
    classList: { toggle(name, on) { el.classes = el.classes || {}; el.classes[name] = on; } },
    attributes: {},                       // session Q: SVG elements (the feed's icons)
    setAttribute(name, value) { this.attributes[name] = String(value); },
    getAttribute(name) { return name in this.attributes ? this.attributes[name] : null; },
    append(...kids) { this.children.push(...kids); },
    prepend(...kids) { this.children.unshift(...kids); },
    replaceChildren(...kids) { this.children = kids; },
    addEventListener(name, fn) { this.listeners[name] = fn; },
    getContext() { return context2d(); },
    querySelector(selector) { return selector === "tbody" ? tbody : null; },
    querySelectorAll(selector) { return selector === "tbody tr" ? tbody.children : []; },
    requestVideoFrameCallback(fn) { this.frameCallbacks.push(fn); },
    play() { this.paused = false; }, pause() { this.paused = true; },
    set currentTime(t) { this._time = t; }, get currentTime() { return this._time; },
  };
  return el;
}

const tbody = makeElement("tbody");
function element(id) {
  if (!elements[id]) {
    elements[id] = makeElement(id === "video" ? "video" : "div", id);
  }
  return elements[id];
}
element("show-walls").checked = true;   // draw everything in the test, including the optional walls
element("show-raw").checked = false;    // the page opens on session G's clean ball
element("show-all-tags").checked = false;   // ...and on session H3's typed tags only
element("live-app").hidden = true;          // index.html's hidden attribute (session M: the live app's line)
element("try-own").hidden = true;           // ...and session O's button on the front

function fakeFetch(url) {
  const file = path.join(DEMO, url);
  if (!fs.existsSync(file)) {
    return Promise.resolve({ ok: false, status: 404 });
  }
  let data = JSON.parse(fs.readFileSync(file, "utf8"));
  if (pendingEvents && url.endsWith("events.json")) {
    data = { status: "pending", rallies: [], rows: [], invalid: [] };
  }
  return Promise.resolve({ ok: true, json: () => Promise.resolve(data) });
}

function HTMLVideoElement() {}
HTMLVideoElement.prototype.requestVideoFrameCallback = () => {};
const sandbox = {
  console, JSON, Math, Number, String, Object, Promise, Map, setTimeout, HTMLVideoElement,
  requestAnimationFrame: () => {},
  document: {
    getElementById: element,
    createElement: (tag) => makeElement(tag),
    createElementNS: (namespace, tag) => makeElement(tag),
    querySelectorAll: () => [],
    addEventListener() {},
    body: makeElement("body"),
  },
  fetch: fakeFetch,
  // Session O: the page opens on the front only at the demo site's root; under the web app's /samples/<clip>/ it
  // opens on the clip, as here. It listens for the address's #clip=<id> (hashchange), which the test never changes.
  location: { pathname: "/samples/demo/", hash: "" },
  addEventListener() {},
};
vm.createContext(sandbox);
// The page loads view3d.js (session I's 3D view) before app.js, which calls into it.
vm.runInContext(fs.readFileSync(path.join(DEMO, "view3d.js"), "utf8"), sandbox);
// DEMO_APP_JS: another copy of app.js (src/tests/test_demo_page.py runs one with LIVE_APP_URL set, as go_live.py sets it).
vm.runInContext(fs.readFileSync(process.env.DEMO_APP_JS || path.join(DEMO, "app.js"), "utf8"), sandbox);
const page = (expression) => vm.runInContext(expression, sandbox);
const flush = () => new Promise((resolve) => setTimeout(resolve, 0));

// Session O: the page in plain words. These read what the page put on screen and check it against the data directly.
const SURFACE_WORDS = { floor: "Bounce", racket: "Hit", glass: "Off the glass", mesh: "Off the fence", net: "Net" };
const clockOf = (seconds) => `${Math.floor(Math.floor(seconds) / 60)}:${String(Math.floor(seconds) % 60).padStart(2, "0")}`;
const descendants = (el) => [el, ...el.children.filter((kid) => typeof kid === "object").flatMap(descendants)];
const findClass = (el, name) => descendants(el).find((d) => (d.className || "").split(" ").includes(name));

// A call in the referee's words: its confidence with the answer when called; below 0.90 its leaning; "Can't tell" with
// no leaning. A list never shows a call the data did not make. Session Q: said short, "In · 0.94" and "Leans in · 0.57".
// Session T: a leaning is "Likely in", with no number beside it (the number is in the message's tooltip).
function checkCallWords(call, text) {
  const p = call.confidence.toFixed(2);
  const likely = /Likely [^·:]+/i;
  const withNumber = new RegExp(`Likely [^·:]+ · ${p.replace(".", "\\.")}`, "i");
  if (call.decision !== "abstain") {
    assert.ok(text.includes(` · ${p}`) && !likely.test(text), `called ${call.kind} ${p} in "${text}"`);
  } else if (call.leaning) {
    assert.ok(likely.test(text) && !withNumber.test(text), `leaning ${call.kind}, no number beside it, in "${text}"`);
    assert.ok(!/Leans/i.test(text), `never "Leans" beside "Likely": "${text}"`);
  } else {
    assert.ok(text.includes("Can't tell"), `no leaning ${call.kind} in "${text}"`);
  }
}

// Session S: the point said plainly, read here from the clip's events.json file (its rally log's point call),
// independently of the page: the team it goes to, "Called" at 0.90 or above or "Likely" below (session T: no number on
// the face; a leaning is never shown as called), the rule in its words (version 1.1's end reasons; version 1.3's own
// words), and the clip frame of its deciding contact; "Can't tell" with the piece that was not seen when there is no
// leaning.
const POINT_RULES = { double_bounce: "Double bounce, LOSER side", net: "Into the net",
                      own_floor: "Fell on the hitter's side", own_fence: "Hit their own fence",
                      wall_first: "Hit their WALL before bouncing", mesh_dead: "Off the fence after its bounce",
                      player_hit: "Hit a player" };

// "Far team" + " won": who won; "Can't tell" stays as it is.
const wonWords = (team, suffix) => (team === "Can't tell" ? team : `${team}${suffix}`);

function expectedPoint(clip) {
  const events = readDemo(`${clip.base || ""}data/${clip.id}/events.json`);
  const log = events.rallies[0];
  const out = log.outcome;
  const ev = out.evidence || {};
  if (ev.no_call || !ev.winner_if_called) {
    const why = out.reason.replace(/^no call: /, "");
    return { team: "Can't tell", line: why.charAt(0).toUpperCase() + why.slice(1), frame: null };
  }
  const deciding = log.events.find((e) => e.type === "contact" && e.frame === ev.frame) || {};
  const reason = ev.end_reason === "other" ? (deciding.surface === "mesh" ? "own_fence" : "own_floor") : ev.end_reason;
  const loser = ev.winner_if_called === "near" ? "far" : "near";
  const rule = ev.calls_version === "1.3" ? ev.rule :
    POINT_RULES[reason].replace("LOSER", loser).replace("WALL", deciding.surface === "glass" ? "glass" : "fence");
  const verdict = out.decision !== "abstain" ? "Called" : "Likely";
  return { team: `${ev.winner_if_called === "near" ? "Near" : "Far"} team`, called: out.decision !== "abstain",
           line: `${verdict} · ${rule}`, frame: ev.frame - events.source_start_frame,
           confidence: out.confidence.toFixed(2), contacts: (ev.chain || ev.contact_frames || []).length };
}

// The event list beside the video: one item per listed row, in order, with its event and surface, its time (m:ss)
// and its calls (a serve shows its verdict; its checks are in its lines; session S: the point in its own words).
function checkEventList(rows, fps) {
  const items = element("event-list").children.filter((item) => item.dataset.event !== undefined);
  assert.strictEqual(items.length, rows.length, "one list item per listed event row");
  items.forEach((item, k) => {
    const row = rows[k];
    assert.strictEqual(item.dataset.event, row.event, `item ${k}: the row's event`);
    assert.strictEqual(item.dataset.surface, row.surface || "", `item ${k}: the row's surface`);
    assert.strictEqual(Number(item.dataset.frame), row.frame, `item ${k}: the row's frame`);
    assert.strictEqual(findClass(item, "ev-time").textContent, clockOf(row.frame / fps), `item ${k}: its time`);
    if (row.event === "outcome") {
      const want = expectedPoint(page("state.clip"));
      assert.strictEqual(findClass(item, "ev-where").textContent, wonWords(want.team, " won"), "the point: who won");
      assert.strictEqual(findClass(item, "ev-call").textContent, want.line, "the point: its call and rule");
      if (want.frame !== null && want.frame >= 0 && want.frame < page("state.clip.n_frames")) {
        assert.strictEqual(row.frame, want.frame, "the point at its deciding contact's time");
      }
      return;
    }
    if (row.event === "contact" && SURFACE_WORDS[row.surface]) {
      assert.strictEqual(findClass(item, "ev-what").textContent, SURFACE_WORDS[row.surface], `item ${k}: its type`);
    }
    const calls = row.event === "serve" ? row.calls.filter((call) => call.kind === "serve") : row.calls;
    const said = findClass(item, "ev-call");
    assert.strictEqual(Boolean(said), calls.length > 0, `item ${k}: calls shown only where the row has calls`);
    calls.forEach((call) => checkCallWords(call, said.textContent));
  });
}

// Session Q: "What happened" is a live feed. At the clip's last frame it lists every listed event once, in order, with
// the type, time and call of events.json (checkEventList); after a seek back to the middle, only the events up to that
// moment; at frame 0, only those at 0; with "Show all", every one again, and without it, back to the moment. Clicking a
// message seeks the video to the middle of its frame.
function checkFeed(clip, rows) {
  const upTo = (frame) => rows.filter((row) => row.frame <= frame);
  const last = clip.n_frames - 1;
  const mid = Math.floor(clip.n_frames / 2);
  for (const frame of [last, mid, 0]) {
    page(`showFrame(${frame}, true)`);
    checkEventList(upTo(frame), clip.fps);
  }
  assert.ok(upTo(mid).length < rows.length, "the mid-point shows fewer events than the end");
  element("feed-all").checked = true;
  element("feed-all").listeners.change();
  checkEventList(rows, clip.fps);
  element("feed-all").checked = false;
  element("feed-all").listeners.change();
  checkEventList(upTo(0), clip.fps);
  page(`showFrame(${last}, true)`);
  const messages = element("event-list").children.filter((item) => item.dataset.event !== undefined);
  const pick = messages[Math.floor(messages.length / 2)];
  pick.children[0].listeners.click();
  const frame = Number(pick.dataset.frame);
  assert.ok(Math.abs(element("video").currentTime - (frame + 0.5) / clip.fps) < 1e-9, "a message seeks to its frame");
  element("video").listeners.seeked();
  assert.strictEqual(page("state.frame"), frame);
  checkEventList(upTo(frame), clip.fps);
}

// Session P: the words drawn on the video for a row are the event list's for the same row (which checkEventList checks
// against the data): its what, who or where and call, joined by " · ", and "not in the rally log" where the list tags it.
function listItemWords(item) {
  const text = (name) => (findClass(item, name) ? findClass(item, name).textContent : "");
  const tag = findClass(item, "ev-tag") ? "not in the rally log" : "";
  return [text("ev-what"), text("ev-where"), text("ev-call"), tag].filter(Boolean).join(" · ");
}

// Seconds in the data's lines ("at 14.41 s") as the video's clock ("0:14"), for the lines drawn before the log.
const plainTimesOf = (text) => text.replace(/(\d+(?:\.\d+)?) s\b/g, (_, seconds) => clockOf(Number(seconds)));

// Session Q: the panel's box has a fixed size, so a line too long for it is drawn as its start ending in "…" (the full
// words are in the feed). A text was drawn as `words` when it is the words, or such a start of them.
const drawnAs = (text, words) => text === words || (text.endsWith("…") && text.length > 1 &&
                                                   words.startsWith(text.slice(0, -1)));
const wasDrawn = (words) => drawnText.some((text) => drawnAs(text, words));

// Session P: every shown tag is drawn once, on its own frame, as its own line of the panel (one line per live tag, in
// order), in the list's words, with the row's event and its calls as the data has them; no internal player id is
// drawn on the video. Session Q: the box shows the newest lines (at most 3), so the check is that the row's own line
// is among them and drawn (cut with "…" if it does not fit).
function checkDrawnWords(tagged, items) {
  tagged.forEach((row, k) => {
    if (!row.badge) return;
    drawnText.length = 0;
    page(`drawOverlay(${row.frame})`);
    const tags = page(`panelLines(${row.frame})`).filter((line) => !line.detail);
    const live = page(`liveBadges(${row.frame})`);
    assert.strictEqual(tags.length, live.length, `one line per live tag at ${row.frame}`);
    const words = listItemWords(items[k]);
    assert.strictEqual(tags[live.indexOf(row)].text, words, `row ${k} drawn in the list's words`);
    const shown = page(`panelLayout(byId("overlay").getContext("2d"), ${row.frame}).rows`);
    const own = shown.find((line) => line.words === words);
    assert.ok(own && drawnAs(own.text, words) && drawnText.includes(own.text), `"${words}" drawn at ${row.frame}`);
    if (row.event === "contact" && SURFACE_WORDS[row.surface]) {
      assert.ok(words.startsWith(SURFACE_WORDS[row.surface]), `row ${k}: its type in "${words}"`);
    }
    const calls = row.event === "serve" ? row.calls.filter((call) => call.kind === "serve") : row.calls;
    if (row.event === "outcome") {                          // session S: the point in its own words
      const want = expectedPoint(page("state.clip"));
      assert.strictEqual(words, `Point · ${wonWords(want.team, " won")} · ${want.line}`, "the point drawn as listed");
    } else {
      calls.forEach((call) => checkCallWords(call, words));
    }
    assert.ok(drawnText.every((text) => !/team_[AB]/.test(text)), `no internal id drawn at ${row.frame}`);
  });
}

// Session Q: with the default switches no panel is drawn on the video: neither its header nor any of its lines, at
// every tag's frame and at frame 0 (the players' names and the side view's words are other texts).
function checkPanelOff(tagged) {
  assert.strictEqual(element("show-badges").checked, false, "the event panel is off by default");
  for (const frame of [0, ...tagged.filter((row) => row.badge).map((row) => row.frame)]) {
    drawnText.length = 0;
    page(`drawOverlay(${frame})`);
    const lines = page(`panelLines(${frame})`).map((line) => line.text);
    assert.ok(!drawnText.includes("Event log"), `no panel header at ${frame}`);
    assert.ok(lines.every((words) => !wasDrawn(words)), `no panel line drawn at ${frame}`);
  }
}

// Session Q: with the switch on, the panel never leaves its fixed box on any frame: the same box (30% of the video's
// width, 20% of its height, bottom left), at most 3 lines, each line's text within the box's width and every line
// between the header and the box's bottom.
function checkPanelBox(clip) {
  const ctx = "byId(\"overlay\").getContext(\"2d\")";
  const box = page("panelBox()");
  assert.deepStrictEqual([box.width, box.height], [Math.round(0.3 * clip.width), Math.round(0.2 * clip.height)]);
  for (let frame = 0; frame < clip.n_frames; frame += 1) {
    const layout = page(`panelLayout(${ctx}, ${frame})`);
    if (!layout) continue;
    assert.strictEqual(JSON.stringify(layout.box), JSON.stringify(box), `the same box at ${frame}`);
    assert.ok(layout.rows.length <= 3, `at most 3 lines at ${frame}`);
    for (const row of layout.rows) {
      const width = 12 * row.text.length;     // context2d's measureText below
      assert.ok(row.x + width <= box.left + box.width - page("PANEL.textRight"), `"${row.text}" fits at ${frame}`);
      assert.ok(row.top >= box.top + page("PANEL.pad + PANEL.header") && row.top + row.height <= box.top + box.height,
                `line inside the box at ${frame}`);
      assert.ok(drawnAs(row.text, row.words), `"${row.text}" is "${row.words}" or its start at ${frame}`);
    }
  }
}

// The summary cards against the rally log's own counts (events.json's rally_stats and rows) and its calls.
function checkSummary() {
  const events = page("state.events");
  const log = events.rows.filter((row) => !row.before_log);
  const steps = events.rally_stats.rallies.filter((r) => r.steps.length).map((r) => r.steps[r.steps.length - 1]);
  const hits = steps.reduce((n, step) => n + step.hits.A + step.hits.B + (step.hits["?"] || 0), 0);
  const bounces = steps.reduce((n, step) => n + step.bounces.near + step.bounces.far, 0);
  assert.strictEqual(hits, log.filter((row) => row.event === "contact" && row.surface === "racket").length);
  assert.strictEqual(bounces, log.filter((row) => row.event === "contact" && row.surface === "floor").length);
  assert.strictEqual(element("sum-shots-value").textContent, `${hits} ${hits === 1 ? "hit" : "hits"}`);
  assert.strictEqual(element("sum-bounces-value").textContent, String(bounces));
  const seconds = events.rally_stats.rallies.reduce((n, r) => n + (r.end - r.start) / events.rally_stats.fps, 0);
  assert.strictEqual(element("sum-length-value").textContent, clockOf(seconds));
  // Session S: the point card names the team (or "Can't tell"), then the call or the leaning and the rule; its ⓘ
  // gives the chain, from the last hit.
  // Session T: who won first ("Far team won the point"), then "Likely" or "Called" and the rule, no number on the face;
  // the ⓘ names the contacts the reading rests on and gives the number in plain words.
  const want = expectedPoint(page("state.clip"));
  const tip = element("sum-point-tip").textContent;
  assert.strictEqual(element("sum-point-value").textContent, wonWords(want.team, " won the point"), "the point card");
  assert.strictEqual(element("sum-point-note").textContent, want.line, "the point card: its call and rule");
  assert.ok(want.called || !element("sum-point-note").textContent.startsWith("Called"), "a leaning never as called");
  assert.ok(!want.called || Number(want.confidence) >= 0.9, "called only at 0.90 or above");
  assert.ok(!want.confidence || !element("sum-point-note").textContent.includes(want.confidence), "no number on its face");
  assert.ok(tip.startsWith("We call a point only when we are at least 90% sure."), `"${tip}"`);
  if (want.team === "Can't tell") {
    assert.match(tip, /sure\. (Last hit: [^;]+, \d+:\d\d|No hit seen)/, "the chain");
  } else {
    assert.ok(tip.includes(`rests on ${want.contacts} contact`), `the contacts it rests on: "${tip}"`);
    assert.ok(tip.includes(` is ${want.confidence}`), `the number in the ⓘ: "${tip}"`);
    assert.ok(want.called || tip.includes("right 7 of 10 times"), "the likely winner's record");
  }
  checkServeCard(events, page("state.clip.fps"));
}

// Session T: the serve card says what was seen first, read here from events.json independently of the page: the
// log's serve and its own-bounce line ("seen": "Serve detected"; "looks like a return": never "Serve detected", the
// hit said to look like the return), then the verdict on its own line: "Called good · p" or "Called fault · p" only
// where the log decided it (0.90 or above), "Likely <answer>, not called" for a leaning (its number in the ⓘ, never on
// the card's face), "Can't tell: <the missing piece>" otherwise.
const SERVE_ANSWERS = { legal: "good", fault: "fault", let: "a let" };
const textOf = (el) => el.children.map((kid) => (typeof kid === "string" ? kid : kid.textContent)).join("");

function checkServeCard(events, fps) {
  const serve = events.rows.find((row) => row.event === "serve" && !row.before_log);
  const found = events.rows.filter((row) => row.event === "found_serve");
  const value = element("sum-serve-value").textContent;
  const note = element("sum-serve-note").textContent;
  const verdict = element("sum-serve-verdict");
  if (!serve) {
    assert.strictEqual(value, found.length ? "Serve not in the log" : "Serve not seen");
    assert.strictEqual(verdict.hidden, !found.length, "a verdict line only for a serve the test found");
    return;
  }
  const own = (events.serve_block || { lines: [] }).lines.map((line) => line.text)
    .find((text) => text.startsWith("Server's own bounce: ")) || "";
  const at = clockOf(serve.frame / fps);
  if (own.includes("looks like a return")) {
    assert.strictEqual(value, found.length ? "Serve not in the log" : "Serve not seen", "never \"Serve detected\"");
    assert.ok(note.startsWith(`The first hit logged, at ${at}, looks like the return`), `"${note}"`);
    assert.ok(verdict.hidden, "no verdict on the card for a hit that looks like the return");
    return;
  }
  assert.strictEqual(value, own.startsWith("Server's own bounce: seen") ? "Serve detected" : "Serve logged");
  assert.ok(note.startsWith(`${at} · `), `the serve's time first: "${note}"`);
  const call = serve.calls.find((c) => c.kind === "serve");
  const words = textOf(verdict);
  const p = call.confidence.toFixed(2);
  assert.ok(!verdict.hidden && words.startsWith("Good or fault: "), `"${words}"`);
  if (call.decision !== "abstain") {
    assert.strictEqual(words, `Good or fault: Called ${SERVE_ANSWERS[call.decision]} · ${p}`);
  } else if (call.leaning) {
    assert.strictEqual(words, `Good or fault: Likely ${SERVE_ANSWERS[call.leaning]}, not called`);
    assert.ok(element("sum-serve-tip").textContent.includes(` is ${p} (`), "the leaning's number is in the ⓘ");
  } else {
    assert.match(words, /^Good or fault: Can't tell: \S/);
  }
  assert.ok(call.decision !== "abstain" || !words.includes("Called"), "a leaning never as called");
  assert.ok(!words.includes("Called") || call.confidence >= 0.9, "called only at 0.90 or above");
  assert.ok(element("sum-serve-tip").textContent.includes("right 5 of 8 times"), "the serve's scored record");
}

// "Raw detections" draws every detection: a ring of the newest point's size (11 px) on its frame.
function checkRawDetections() {
  element("show-raw").checked = true;
  for (const [frame, x, y] of page("state.overlay.ball")) {
    drawnArcs.length = 0;
    page(`drawOverlay(${frame})`);
    assert.ok(drawnArcs.some(([ax, ay, r]) => ax === x && ay === y && r === 11), `raw detection at frame ${frame}`);
  }
  element("show-raw").checked = false;
}

// Session Q: the match view against the rallies' own data. Each rally's expected verdict is read here from its clip's
// events.json (the point's call inside the rally's frames) and the team on that side from its overlay.json's players
// (the slot each named player has on most frames), independently of the page, which reads the side's team from the
// hits; then the strip's blocks (one per rally, in order, coloured by the verdict), the scoreboard's numbers (kept
// apart: called, leans, can't tell) and the totals row. A leaning is never shown as a called point.
const readDemo = (rel) => JSON.parse(fs.readFileSync(path.join(DEMO, rel), "utf8"));

function overlayTeams(overlay) {
  const counts = new Map();
  for (const entry of overlay.players) {
    for (const player of entry.players) {
      if (player.name && player.slot) {
        const slots = counts.get(player.name) || new Map();
        slots.set(player.slot, (slots.get(player.slot) || 0) + 1);
        counts.set(player.name, slots);
      }
    }
  }
  const sideOf = (letter) => {
    const name = [...counts.keys()].find((n) => n.startsWith(`team_${letter}`));
    return name ? [...counts.get(name).entries()].sort((a, b) => b[1] - a[1])[0][0].split("_")[0] : null;
  };
  return { near: ["A", "B"].find((l) => sideOf(l) === "near") || null, far: ["A", "B"].find((l) => sideOf(l) === "far") || null };
}

// The verdict from a point's call and the team on each side: called (decided), leans, "side" (a side but no team named
// there) or can't tell.
function expectedVerdict(call, teams) {
  const said = !call ? null : call.decision !== "abstain" ? call.decision : (call.leaning || "").split(" ")[0];
  const side = said === "near" || said === "far" ? said : null;
  const team = side ? teams[side] : null;
  return { team, decision: call && call.decision,
           verdict: !side ? "cant" : !team ? "side" : call.decision !== "abstain" ? "called" : "leans" };
}

// From each clip's events.json: one per rally of its log (the demo's matches).
function expectedRallies(clips) {
  return clips.flatMap((clip) => {
    const base = clip.base || "";
    const events = readDemo(`${base}data/${clip.id}/events.json`);
    const teams = overlayTeams(readDemo(`${base}data/${clip.id}/overlay.json`));
    return events.rally_stats.rallies.map((rally) => {
      const outcome = events.rows.find((row) => row.event === "outcome" && rally.start <= row.frame && row.frame <= rally.end);
      const call = outcome ? outcome.calls.find((c) => c.kind === "rally_outcome") : null;
      const last = rally.steps[rally.steps.length - 1];
      return { ...expectedVerdict(call, teams), clip: clip.id, seconds: (rally.end - rally.start) / events.rally_stats.fps,
               hits: last ? last.hits.A + last.hits.B + (last.hits["?"] || 0) : 0,
               bounces: last ? last.bounces.near + last.bounces.far : 0 };
    });
  });
}

// From a run's event log (a sample match): every rally it logged, in time order, its call as the page data's builder
// reads it (the stated winner, none for a no-call); the team from its clip's overlay where the run cut a clip. For a
// rally with a clip, the log's counts and call equal the clip's own rally_stats and point row.
function expectedLogRallies(log, clips) {
  return Object.values(log.shots).sort((a, b) => a.start_frame - b.start_frame).map((rally) => {
    const clip = clips.find((c) => c.shot_id === rally.shot_id);
    const evidence = rally.outcome.evidence || {};
    const call = { decision: rally.outcome.decision, confidence: rally.outcome.confidence,
                   leaning: evidence.no_call ? null : `${evidence.winner_if_called || "?"} wins` };
    const teams = clip ? overlayTeams(readDemo(`${clip.base}data/${clip.id}/overlay.json`)) : { near: null, far: null };
    const count = (surface) => rally.events.filter((e) => e.type === "contact" && e.surface === surface).length;
    const want = { ...expectedVerdict(call, teams), clip: clip ? clip.id : null, hits: count("racket"),
                   bounces: count("floor"), seconds: (rally.end_frame - rally.start_frame) / (30000 / 1001) };
    if (clip) {
      const own = expectedRallies([clip]);
      assert.strictEqual(own.length, 1, `${clip.id}: one rally log`);
      assert.strictEqual(JSON.stringify([own[0].hits, own[0].bounces, own[0].verdict, own[0].team]),
                         JSON.stringify([want.hits, want.bounces, want.verdict, want.team]), `${clip.id}: log = page data`);
    }
    return want;
  });
}

async function checkMatch(title, clips, log = null) {
  sandbox.testClips = clips;
  sandbox.testLog = log;
  const rallies = await page(log ? "logMatchRallies(testLog, testClips)" : "loadMatchRallies(testClips)");
  const expected = log ? expectedLogRallies(log, clips) : expectedRallies(clips);
  assert.strictEqual(rallies.length, expected.length, `${title}: one rally per rally log`);
  rallies.forEach((rally, k) => {
    const want = expected[k];
    assert.strictEqual(rally.team, want.team, `${title} rally ${k + 1}: the side's team`);
    assert.strictEqual(rally.verdict, want.verdict, `${title} rally ${k + 1}: called, leans or can't tell`);
    assert.ok(rally.verdict !== "called" || want.decision !== "abstain", `${title} rally ${k + 1}: a leaning is not a call`);
    assert.ok(Math.abs(rally.seconds - want.seconds) < 1e-9 && rally.hits === want.hits && rally.bounces === want.bounces);
    assert.strictEqual(rally.clip ? rally.clip.id : null, want.clip, `${title} rally ${k + 1}: its clip page`);
  });
  sandbox.testMatch = { title, facts: "", rallies };
  const block = page("matchBlock(testMatch, () => {})");
  const strip = descendants(block).filter((d) => (d.className || "").split(" ").includes("strip-block"));
  const colours = page("TEAM_COLOURS");
  const rgba = (hex) => `rgba(${[1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)).join(", ")}, 0.35)`;
  assert.strictEqual(strip.length, expected.length, `${title}: one block per rally`);
  strip.forEach((el, k) => {
    const want = expected[k];
    const colour = want.verdict === "cant" ? page("CANT_TELL_COLOUR") : want.verdict === "side" ?
      page("SIDE_ONLY_COLOUR") : want.verdict === "called" ? colours[`team_${want.team}`] : rgba(colours[`team_${want.team}`]);
    assert.strictEqual(el.style.background, colour, `${title} block ${k + 1}: its colour`);
    assert.strictEqual(el.dataset.verdict, want.verdict);
    assert.strictEqual(el.style.flexGrow, String(want.seconds), `${title} block ${k + 1}: as wide as the rally is long`);
    assert.strictEqual(findClass(el, "strip-number").textContent, String(k + 1));
  });
  // Session T: the scoreboard says "Called" and "Likely", never "Leans"; a block's tooltip says "Called for ... · p"
  // only for a called point (0.90 or above), "Likely won by ..." for a leaning, "Can't tell" otherwise.
  const heads = descendants(block).filter((d) => (d.className || "").split(" ").includes("sb-head"));
  assert.strictEqual(JSON.stringify(heads.map((h) => h.children.filter((k) => typeof k === "string").join(""))),
                     JSON.stringify(["Called", "Likely"]), `${title}: the scoreboard's heads`);
  strip.forEach((el, k) => {
    const want = expected[k];
    const words = el.title.split(" · ").slice(2).join(" · ");
    if (want.verdict === "called") {
      assert.ok(words.startsWith("Called for ") && rallies[k].call.confidence >= 0.9, `${title} block ${k + 1}: "${words}"`);
    } else if (want.verdict === "cant") {
      assert.ok(words.startsWith("Can't tell"), `${title} block ${k + 1}: "${words}"`);
    } else {
      assert.ok(words.startsWith("Likely won by ") && !/\d\.\d\d/.test(words), `${title} block ${k + 1}: "${words}"`);
    }
    assert.ok(!/Leans/.test(el.title), `${title} block ${k + 1}: never "Leans"`);
  });
  const count = (team, verdict) => expected.filter((r) => r.team === team && r.verdict === verdict).length;
  const numbers = descendants(block).filter((d) => (d.className || "").split(" ").includes("sb-num")).map((d) => d.textContent);
  const others = (verdict) => expected.filter((r) => r.verdict === verdict).length;
  const board = [count("A", "called"), count("A", "leans"), count("B", "called"), count("B", "leans"), others("cant"),
                 ...(others("side") ? [others("side")] : [])];
  assert.strictEqual(JSON.stringify(numbers), JSON.stringify(board.map(String)), `${title}: the scoreboard`);
  const sum = (key) => expected.reduce((n, r) => n + r[key], 0);
  assert.ok(findClass(block, "match-totals").textContent.startsWith(`Shots ${sum("hits")} · Bounces ${sum("bounces")} ·`));
  return expected;
}

async function checkMatches() {
  const groups = page("demoMatches(state.demoClips)");
  assert.strictEqual(JSON.stringify(groups.map((g) => g.clips.length)), "[6,2]", "Rotterdam's 6 rallies and Kuwait's 2");
  for (const group of groups) {
    const ids = group.clips.map((clip) => clip.id).join(", ");
    const expected = await checkMatch(group.title, group.clips);
    console.log(`match ok: ${group.title} (${ids}): ${expected.map((r) => r.verdict + (r.team || "")).join(" ")}`);
  }
  const samples = fs.existsSync(path.join(DEMO, "matches", "index.json")) ? readDemo("matches/index.json").matches : [];
  for (const entry of samples) {
    const base = `matches/${entry.id}/`;
    const clips = readDemo(`${base}data/clips.json`).clips.map((clip) => ({ ...clip, base }));
    const log = readDemo(`${base}event_log.json`);
    const expected = await checkMatch(entry.title, clips, log);
    assert.ok(entry.title.endsWith(`, ${expected.length} rallies`), `"${entry.title}": its count of rallies`);
    console.log(`match ok: ${entry.title}: ${expected.map((r) => r.verdict + (r.team || "")).join(" ")}`);
  }
}

// Session S: session P's players' cards are back (session Q's charts are gone). On every clip, one card per player of
// scouting.json, in its order, named by where they play: each metric a tile with its label and scouting.json's value
// as the page formats it, the heat map, the flag with its why, and "Winners and errors" withheld with why; "Points won
// by court end" withheld too. (Session P's page test had no player assertions; this one is new.)
// A metric's value as session P's card writes it, written out here so the check does not read the page's own formatter.
function cardValue(metric, value) {
  const pct = (v) => `${(100 * v).toFixed(0)}%`;
  if (metric === "zone_share") return ["net", "transition", "back"].map((zone) => pct(value[zone])).join(" / ");
  if (metric === "lateral_share") return pct(value);
  if (metric.endsWith("_m")) return `${value.toFixed(1)} m`;
  if (metric === "distance_m_per_min") return `${value.toFixed(0)} m`;
  return Number.isInteger(value) ? String(value) : value.toFixed(2);
}

// Session T: the cards sit in a details element (index.html, id "players") that starts closed; the page's script never
// opens it, a person does. So the check finds it closed, opens it as a person would, checks the cards as before, and
// closes it again (src/tests/test_demo_page.py checks the HTML: closed on load, its title row the one thing that opens it).
function checkCards() {
  const section = element("players");
  assert.ok(!section.open, "the players' section is closed until a person opens it");
  section.open = true;
  checkCardsShown();
  section.open = false;
}

function checkCardsShown() {
  const scouting = page("state.scouting");
  const names = Object.keys(scouting.players);
  const cards = element("scouting").children.filter((el) => (el.className || "").split(" ").includes("scout") &&
                                                      !(el.className || "").includes("sides"));
  assert.strictEqual(cards.length, names.length, "one card per player");
  cards.forEach((card, k) => {
    const panel = scouting.players[names[k]];
    const all = descendants(card);
    assert.ok(all.some((d) => d.tag === "h3" && d.textContent === page(`personName(${JSON.stringify(names[k])})`)),
              `${names[k]}: named by where they play`);
    const tiles = all.filter((d) => (d.className || "").split(" ").includes("metric") && !d.className.includes("heat"));
    const metrics = ["positioning", "movement"].flatMap((group) => Object.entries(panel[group]))
      .filter(([metric]) => metric !== "heatmap_seconds");
    assert.strictEqual(tiles.length, metrics.length, `${names[k]}: a tile per metric`);
    metrics.forEach(([metric, value], j) => {
      const label = findClass(tiles[j], "metric-label").textContent;
      const shown = findClass(tiles[j], "metric-value").textContent;
      assert.strictEqual(label, page(`METRIC_LABELS[${JSON.stringify(metric)}]`) || metric, `${metric}: its label`);
      assert.strictEqual(shown, cardValue(metric, value.value), `${metric}: scouting.json's value`);
    });
    assert.ok(all.some((d) => d.className === "heatmap"), `${names[k]}: where they stood`);
    const flag = all.find((d) => (d.className || "").startsWith("trust "));
    assert.ok(flag && ["Reliable", "Indicative", "Unreliable"].includes(flag.textContent), `${names[k]}: the flag`);
    const why = findClass(card, "scout-why");
    assert.ok(why.children.length >= 1 && why.children[0].textContent.startsWith(`${flag.textContent}: `), "its why");
    const withheld = findClass(card, "withheld");
    assert.ok(withheld && descendants(withheld).some((d) => d.textContent === "Withheld"), "winners and errors withheld");
    assert.ok(descendants(withheld).some((d) => d.textContent.startsWith("Why: ")), "with why");
  });
  if (scouting.sides) {
    const sides = element("scouting").children.find((el) => (el.className || "").includes("sides"));
    assert.ok(descendants(sides).some((d) => d.textContent === "Points won by court end"), "points by court end");
    assert.ok(descendants(sides).some((d) => d.textContent === "Withheld"), "points by court end withheld");
  }
}

// Present a clip frame, as the browser does when it shows a new video frame.
function present(frame) {
  const video = element("video");
  const callbacks = video.frameCallbacks.splice(0);
  callbacks.forEach((cb) => cb(0, { mediaTime: frame / page("state.clip.fps") }));
}

async function checkClip(index) {
  const picker = element("clip-picker");
  picker.value = String(index);
  if (index > 0) {
    picker.listeners.change();
  }
  for (let i = 0; i < 10; i += 1) await flush();
  const clip = page("state.clip");
  const rows = page("state.events.rows");
  // Session H3: one table row per event row whose tag shows; "all contacts" brings back every row.
  const tagged = rows.filter((row) => !row.tag || row.tag === "shown");
  // Session L: a clip with play before its rally log has one more table row, the header line above that play.
  const beforeLog = page("state.events.before_log");
  const header = beforeLog ? 1 : 0;
  assert.strictEqual(tbody.children.length, tagged.length + header, "one table row per shown event row");
  assert.match(element("tags-note").textContent, /^\d+ untyped contacts hidden; \d+ merged/);
  assert.match(element("frame-readout").textContent, /^clip frame 0 \/ \d+ · source frame \d+/);   // as loaded
  checkFeed(clip, tagged);                                  // session O's list check, run against session Q's feed
  element("show-all-tags").checked = true;
  element("show-all-tags").listeners.change();
  assert.strictEqual(tbody.children.length, rows.length + header, "every event row with all contacts ticked");
  page(`showFrame(${clip.n_frames - 1}, true)`);
  checkEventList(rows, clip.fps);                           // session O: every row of events.json
  element("show-all-tags").checked = false;
  element("show-all-tags").listeners.change();
  page(`showFrame(${clip.n_frames - 1}, true)`);            // the feed with every listed event, for the checks below
  checkSummary();                                           // session O
  checkCards();                                             // session S: P's cards back

  if (beforeLog) {
    // Session L: the header line is drawn from the first frame until the log's start, and the side view never
    // draws a row from before the log. Session P: its times as the video's clock.
    const headerText = plainTimesOf(beforeLog.text);
    for (const frame of [0, beforeLog.until - 1]) {
      assert.strictEqual(page(`panelLines(${frame})`)[0].text, headerText, `the header on top at ${frame}`);
    }
    assert.ok(page(`panelLines(${beforeLog.until})`).every((line) => line.text !== headerText), "gone at the log");
    assert.ok(page("logRows()").every((row) => !row.before_log), "logRows leaves out the rows before the log");
  }
  // Session P: the list's items in order, one per shown row (checkEventList), give the words drawn on the video.
  // Session Q: the panel is off by default; switched on, P's checks hold and its box never grows.
  const items = element("event-list").children.filter((item) => item.dataset.event !== undefined);
  checkPanelOff(tagged);
  element("show-badges").checked = true;
  checkDrawnWords(tagged, items);
  checkPanelBox(clip);
  // A presented frame at the first shown badge shows that badge (session P: in the list's words).
  const withBadge = rows.find((row) => row.badge && (!row.tag || row.tag === "shown"));
  drawnText.length = 0;
  present(withBadge.frame);
  if (withBadge.frame === 0) {            // session L: a tag at frame 0, the frame already shown: draw it again
    page("showFrame(0, true)");
  }
  const withBadgeWords = listItemWords(items[tagged.indexOf(withBadge)]);
  assert.ok(wasDrawn(withBadgeWords), `badge "${withBadgeWords}" drawn at frame ${withBadge.frame}`);
  // The frozen logs are calibrated on dev, so the header no longer says "leanings uncalibrated".
  assert.ok(drawnText.includes("Event log"), "the event panel's header is drawn");
  // Session J: every shown tag takes the panel's bottom line (the last drawn) on its own frame, and its table row is
  // the one "current" row; older rows still in the panel are only "recent".
  for (const row of tagged.filter((r) => r.badge)) {
    const lines = page(`liveBadges(${row.frame})`);
    assert.strictEqual(lines[lines.length - 1].frame, row.frame, `tag at ${row.frame} on the bottom line at once`);
  }
  const later = tagged.find((row) => row.badge && row.frame > withBadge.frame &&
                                     row.frame < withBadge.frame + page("BADGE_FRAMES"));
  if (later) {
    present(later.frame);
    for (const tr of tbody.children) {
      const start = Number(tr.dataset.frame);
      assert.strictEqual(Boolean(tr.classes.current), start === later.frame, `row ${start} current at ${later.frame}`);
      if (start === withBadge.frame) assert.strictEqual(tr.classes.recent, true, "the older row is recent");
    }
    present(withBadge.frame);
  }
  const players = page(`state.index.players.get(${withBadge.frame}) || []`);
  assert.ok(players.every((p) => typeof p.minimap === "string"), "every player has a minimap status from the build");
  assert.ok(rows.every((row) => !row.badge || typeof row.kind === "string"), "every badged row has a kind");
  assert.ok(element("frame-readout").textContent.includes(`source frame ${withBadge.frame + clip.source_start_frame}`));
  // Session K2: the serve's block is drawn under the serve's line, and the clip's line before its first tag at frame 0.
  // Session P: each line in the list's words, as the serve's item shows them (the server's line is the serve's own).
  // Session Q: the box holds 3 lines, so under the serve's own line it draws its first detail lines (the rest are in
  // the feed), each one of the item's lines in order.
  const block = page("state.events.serve_block");
  if (block) {
    drawnText.length = 0;
    present(block.frame);
    const serveItem = items[tagged.findIndex((row) => row.event === "serve")];
    const shownLines = descendants(serveItem).filter((d) => d.className === "ev-line").map((d) => d.textContent);
    assert.strictEqual(shownLines.length, block.lines.filter((line) => !line.text.startsWith("Server: ")).length);
    const drawnDetails = page(`panelLayout(byId("overlay").getContext("2d"), ${block.frame}).rows`)
      .filter((row) => row.detail && row.colour === null).map((row) => row.text);
    assert.ok(drawnDetails.length >= Math.min(1, shownLines.length), "the serve's first line is drawn under it");
    drawnDetails.forEach((text, k) => {
      assert.ok(drawnAs(text, shownLines[k]) && drawnText.includes(text), `serve line "${shownLines[k]}" drawn`);
    });
  }
  // K2's line before the first tag; session L's header over the play before the log replaces it where there is one.
  const before = page("state.events.before_first_tag");
  if (before && before.until > 0 && !beforeLog) {
    drawnText.length = 0;
    present(0);
    assert.ok(wasDrawn(plainTimesOf(before.text)), `"${before.text}" drawn at frame 0, its times as m:ss`);
  }
  element("show-badges").checked = false;

  // Session K3: the page opens on the whole-rally fit (FLIGHTS_DEFAULT); the checked flights first, as before.
  const source = element("flights-source");
  assert.strictEqual(source.value, "v2", "the side view opens on the whole-rally fit");
  source.value = "checked";
  source.listeners.change();

  // A presented frame inside a labelled flight that passed the physics checks draws its numbers (speed, height or
  // "uncertain") in the side view; a flight that failed draws nothing until "show rejected flights" is ticked,
  // then its failed check in grey; an inferred arc is labelled "inferred, no detections".
  const flights = page("state.overlay.flights") || [];
  const checks = page("state.overlay.side_view.checks");
  const labelled = flights.find((flight, i) => flight.label && checks[i].failed.length === 0);
  if (labelled) {
    drawnText.length = 0;
    present(labelled.first);
    assert.ok(drawnText.includes(labelled.label), `side-view label "${labelled.label}" drawn`);
  }
  const rejectedAt = checks.findIndex((check) => check.failed.length > 0);
  if (rejectedAt >= 0) {
    const rejected = flights[rejectedAt];
    element("show-rejected").checked = false;
    drawnText.length = 0;
    present(rejected.first + 1);
    assert.ok(!drawnText.includes(rejected.label), "a rejected flight's numbers are not drawn");
    element("show-rejected").checked = true;
    drawnText.length = 0;
    present(rejected.first + 2);
    assert.ok(drawnText.includes(checks[rejectedAt].failed.join(", ")), "the rejected flight's check is drawn");
  }
  const arc = (page("state.overlay.side_view.inferred") || [])[0];
  if (arc) {
    drawnText.length = 0;
    present(arc.first + 1);
    assert.ok(drawnText.includes("inferred, no detections"), "an inferred arc is labelled");
  }
  assert.match(element("side-caption").textContent, /^This clip: \d+ of \d+ fitted flights drawn solid/);

  // Session K3, the whole-rally fit: its caption and hidden count; inside a drawn flight the ball's half is named,
  // where no solid path is drawn it is "not tracked here"; a hidden flight shows its checks with "show rejected".
  source.value = "v2";
  source.listeners.change();
  const v2 = page("state.overlay.side_view_v2");
  assert.match(element("side-caption").textContent, /^Version 2 preview: one physics model for the whole rally/);
  assert.strictEqual(element("rejected-count").textContent, String(v2.flights.filter((f) => !f.drawn).length));
  const drawnFlight = v2.flights.find((f) => f.drawn);
  drawnText.length = 0;
  page(`showFrame(${drawnFlight.first + 1}, true)`);
  const half = drawnFlight.points_m[1][1] < 10 ? "near" : "far";
  assert.ok(drawnText.includes(`ball: ${half} court`), `"ball: ${half} court" in a drawn flight`);
  const solid = page("sidePaths().solid");
  const untracked = [...Array(clip.n_frames).keys()].find((f) => solid.every((p) => f < p.first || f > p.last));
  if (untracked !== undefined) {
    drawnText.length = 0;
    page(`showFrame(${untracked}, true)`);
    assert.ok(drawnText.includes("ball: not tracked here"), `"not tracked here" at frame ${untracked}`);
  }
  const hiddenFlight = v2.flights.find((f) => !f.drawn);
  element("show-rejected").checked = true;
  drawnText.length = 0;
  page(`showFrame(${hiddenFlight.first + 2}, true)`);
  assert.ok(drawnText.includes(hiddenFlight.failed.join(", ")), "a hidden fit flight's checks are drawn");

  // Session L, the whole rally rebuilt (where the clip has it): its caption, no rejected paths, the ball's half named
  // on the path (solid or dashed), and the video's rebuilt trail draws; then both switches back to their defaults.
  const rebuild = page("state.overlay.rebuild");
  if (rebuild) {
    source.value = "rebuild";
    source.listeners.change();
    assert.match(element("side-caption").textContent, /^Version 2 preview: each shot runs from the hitter's racket/);
    assert.strictEqual(element("rejected-count").textContent, "0");
    const k = rebuild.points_m.findIndex((p) => p !== null);
    drawnText.length = 0;
    page(`showFrame(${rebuild.first + k}, true)`);
    assert.ok(drawnText.includes(`ball: ${rebuild.points_m[k][1] < 10 ? "near" : "far"} court`), "rebuilt: ball now");
    element("ball-path").value = "rebuild";
    page(`showFrame(${rebuild.first + k + 5}, true)`);
    element("ball-path").value = page("BALL_PATH_DEFAULT");
    source.value = page("FLIGHTS_DEFAULT");
    source.listeners.change();
  }

  // Session I: the 3D view's broadcast camera (the camera sample at a frame, at the source's 1920 px) puts the
  // near-left floor corner exactly where the overlay's walls (projected by the pipeline through the same camera)
  // put it, and within 12 px of the frame's homography court line: the camera fitted to that homography is off it
  // by a median 2 px, at most 10 px at a near corner, on the demo clips (session I). Every preset then draws.
  const view = page("state.overlay.view3d");
  const walls = page("state.overlay.walls").find((s) => view.cameras.some((cam) => cam.frame === s.frame));
  if (walls) {
    const project = page(`broadcastProjection({ width: 1920, height: 1080 }, ${walls.frame})`);
    const corner = project([0, 0, 0]);
    const glass = walls.panels.find((panel) => panel.wall === "near_back" && panel.material === "glass");
    assert.ok(Math.hypot(corner[0] - glass.px[0][0], corner[1] - glass.px[0][1]) < 0.5, `corner ${corner}`);
    const court = page("state.overlay.court").find((s) => s.frame === walls.frame);
    const near = court.lines[page("state.overlay.court_line_names").indexOf("near_back_wall")];
    assert.ok(Math.hypot(corner[0] - near[0], corner[1] - near[1]) < 12, `corner ${corner} vs line ${near}`);
  }
  for (const name of ["side", "top", "broadcast"]) {
    page(`setView3d("${name}")`);
    present(flights.length ? flights[0].first + 1 : 0);
  }

  // The clean ball by default, its note saying so; the raw switch brings back every detection, and back again.
  assert.ok(page("state.overlay.ball_clean.pieces.length") > 0, "the build wrote the clean ball's pieces");
  // Session H3: "track" mode's note, or "strict" mode's (sessions G and H) when the switch is set back.
  assert.match(element("ball-note").textContent,
               /^Ball: (shown wherever its track is consistent|confirmed path segments only)/);
  const ringFrame = page("state.overlay.ball_clean.ring.length ? state.overlay.ball_clean.ring[0][0] : 0");
  present(ringFrame);
  element("show-raw").checked = true;
  element("show-raw").listeners.change();
  assert.match(element("ball-note").textContent, /^Ball: raw detections/);
  element("show-raw").checked = false;
  element("show-raw").listeners.change();
  // Session H3: "track" mode's note, or "strict" mode's (sessions G and H) when the switch is set back.
  assert.match(element("ball-note").textContent,
               /^Ball: (shown wherever its track is consistent|confirmed path segments only)/);

  // Clicking the last row seeks to the middle of its frame; "seeked" then shows exactly that frame.
  const last = tbody.children[tbody.children.length - 1];
  last.listeners.click();
  const frame = Number(last.dataset.frame);
  assert.ok(Math.abs(element("video").currentTime - (frame + 0.5) / clip.fps) < 1e-9);
  element("video").listeners.seeked();
  assert.strictEqual(page("state.frame"), frame);
  assert.strictEqual(element("events-status").hidden, true);
  checkRawDetections();                                     // session O
  return clip.id;
}

(async () => {
  for (let i = 0; i < 10; i += 1) await flush();
  const clips = JSON.parse(fs.readFileSync(path.join(DEMO, "data", "clips.json"), "utf8")).clips;
  const seen = [];
  for (let i = 0; i < clips.length; i += 1) {
    seen.push(await checkClip(i));
  }
  assert.deepStrictEqual(seen, clips.map((clip) => clip.id));
  await checkMatches();                                     // session Q

  // The minimap's marker window, as in src/tests/test_viz_render.py: the last 4 of 6 s, fading over the last 3 s.
  // (Arrays made inside the vm sandbox have its own prototypes, so compare them as JSON.)
  const markers = (frame) => page(`recentMarkers([0, 10, 20, 30, 40, 300].map((frame) => ({ frame })), ${frame})`);
  const frames = (frame) => JSON.stringify(markers(frame).map(([item]) => item.frame));
  assert.strictEqual(frames(40), "[10,20,30,40]");
  assert.ok(markers(40).every(([, opacity]) => opacity === 1));
  assert.ok(Math.abs(markers(145)[0][1] - 0.5) < 1e-9);
  assert.strictEqual(frames(200), "[30,40]");

  // The rally-stats line, with padel.viz.events_data.stats_line's counts (src/tests/test_viz_data.py); session P: the teams
  // named by where they play in this rally (the last clip's), as the event list names them.
  page(`state.events.rally_stats = { fps: 30, rallies: [{ rally: 1, start: 2, end: 3000, steps: [
    { frame: 2, hits: { A: 1, B: 0, "?": 0 }, bounces: { near: 0, far: 0 } },
    { frame: 10, hits: { A: 1, B: 0, "?": 0 }, bounces: { near: 0, far: 1 } }] }] }`);
  assert.strictEqual(page("statsLine(1)"), null);
  const sideOf = (letter) => [...page("state.people")].find(([name]) => name.startsWith(`team_${letter}`))[1].split("_")[0];
  assert.strictEqual(page("statsLine(12)"),
                     `Rally 1 · 0:00 · hits: ${sideOf("A")} team 1, ${sideOf("B")} team 0 · bounces: 0 near, 1 far`);
  assert.ok(page("statsLine(2252)").startsWith("Rally 1 · 1:15 ·"));

  pendingEvents = true;
  element("clip-picker").listeners.change();
  for (let i = 0; i < 10; i += 1) await flush();
  assert.strictEqual(element("events-status").hidden, false, "pending events show the banner");
  assert.strictEqual(tbody.children.length, 0);
  present(5);
  // Session M: "Try it on your own clip" shows only once src/scripts/go_live.py has set LIVE_APP_URL.
  const liveApp = page("LIVE_APP_URL");
  assert.strictEqual(element("live-app").hidden, !liveApp, "the live app's line shows only when its link is set");
  if (liveApp) {
    assert.strictEqual(element("live-app").children[0].href, liveApp);
  }
  // Session O: the front's "Try your own clip" button follows the same link, hidden while it is empty.
  assert.strictEqual(element("try-own").hidden, !liveApp, "the front's button shows only when the link is set");
  if (liveApp) {
    assert.strictEqual(element("try-own").href, liveApp);
  }
  console.log(`demo page ok: ${seen.join(", ")}`);
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
