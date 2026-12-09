// Drives src/review/review.js through a whole review by key presses, with a minimal fake DOM and fetch,
// and checks every answer it posts. Run by src/tests/test_review_page.py (needs node; no browser).
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const assert = require("assert");

const FPS = 30000 / 1001;
const posted = [];
const elements = {};
let keyHandler = null;

function element(id) {
  if (!elements[id]) {
    elements[id] = {
      id, hidden: false, textContent: "", innerHTML: "", className: "", src: "", style: {}, paused: true,
      clientWidth: 1280, clientHeight: 720, listeners: {}, frameCallbacks: [], _time: 0,
      classList: {toggle() {}},
      addEventListener(name, fn) { this.listeners[name] = fn; },
      getContext() { return {clearRect() {}, beginPath() {}, arc() {}, stroke() {}}; },
      getBoundingClientRect() { return {left: 0, top: 0, width: 1280, height: 720}; },
      requestVideoFrameCallback(fn) { this.frameCallbacks.push(fn); },
      // A real video's play() returns a promise; the page's lead-up videos call .catch() on it.
      play() { this.paused = false; return Promise.resolve(); }, pause() { this.paused = true; }, blur() {},
      set currentTime(t) { this._time = t; }, get currentTime() { return this._time; },
    };
  }
  return elements[id];
}

function state() {
  const shots = [
    {shot_id: 1, start_frame: 450, end_frame: 750, split: "dev", prelabel: "live", p_live: 0.9},
    {shot_id: 2, start_frame: 4000, end_frame: 4300, split: "eval", prelabel: "replay", p_live: 0.2}];
  const contacts = [
    {id: 0, frame: 4010, ball_px: [900, 650], type: "racket", side: "near", player_slot: "near_right", notes: [], p: 0.5, p_in: null},
    {id: 1, frame: 4040, ball_px: [800, 350], type: "glass", side: "far", player_slot: null, notes: [], p: 0.5, p_in: null}];
  return {
    plan: {seed: 1, quota: {eval: 1, dev: 1}, part1_shots: [1, 2],
           part2_order: [{shot_id: 2, split: "eval"}, {shot_id: 1, split: "dev"}], part3_frames: []},
    proposals: {meta: {proposals_commit: "x"}, shots,
                pool: {"2": {contacts, track: [[4012, 910, 640]],
                             rally: {start_frame: 4010, end_frame: 4100, cut_before_end: false,
                                     serve: {frame: 4010, ball_px: [900, 650], player_slot: "near_right"}}, H: null},
                       "1": {contacts: [], track: [], rally: null, H: null}},
                part3: [{frame: 4100, shot_id: 2, tracked_px: null}]},
    answers: {}};
}

const sandbox = {
  console, JSON, Math, Number, String, Object, Promise, setTimeout,
  window: {addEventListener() {}},
  document: {
    getElementById: element,
    querySelectorAll() { return []; },
    addEventListener(name, fn) { if (name === "keydown") keyHandler = fn; },
  },
  fetch(url, options) {
    if (url === "/api/state") return Promise.resolve({json: () => Promise.resolve(state())});
    posted.push(JSON.parse(options.body));
    return Promise.resolve({json: () => Promise.resolve({ok: true, problems: []})});
  },
};
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "..", "review", "review.js"), "utf8"), sandbox);

const flush = () => new Promise((resolve) => setTimeout(resolve, 0));
// Answers are posted on a promise chain, so let it run before looking at them.
async function press(key, extra = {}) { keyHandler({key, preventDefault() {}, ...extra}); await flush(); await flush(); }
const page = (expression) => vm.runInContext(expression, sandbox);
const last = (key) => posted.filter((p) => p.key === key).slice(-1)[0].value;

// Present the frame the video was asked for, as Chrome does after a seek.
function present() {
  const video = element("video"), frame = Math.floor(video._time * FPS);
  const callbacks = video.frameCallbacks.splice(0);
  callbacks.forEach((cb) => cb(0, {mediaTime: frame / FPS}));
}

(async () => {
  await flush();
  // Part 1: Y takes the pre-label, L overrides it, X adds a missed cut.
  await press("y"); await press("x"); await press("l");
  assert.strictEqual(last("shot:1").class, "live");
  assert.strictEqual(last("shot:2").class, "live");
  assert.strictEqual(last("shot:2").missed_cuts, 1);
  assert.strictEqual(last("shot:1").missed_cuts, 0);

  // Part 2, rally 1 is eval shot 2 (first in the plan's order). Contacts: Y, then G is changed to F, then in/out.
  page("S.part = 2");
  await press("y"); await press("f"); await press("k");
  let rally = last("rally:2");
  assert.deepStrictEqual(rally.contacts, {"0": {verdict: "yes"}, "1": {verdict: "floor", in_out: "out"}});
  assert.strictEqual(rally.contacts_done, true);

  // Misses: pause, A, click the ball, type N (net), then Enter.
  present();
  await press("a");
  element("video").listeners.click({clientX: 640, clientY: 360});
  await flush();
  await press("n");
  rally = last("rally:2");
  assert.deepStrictEqual(rally.added, [{frame: 4010, x: 960, y: 540, type: "net", side: null}]);
  await press("Enter");
  assert.strictEqual(last("rally:2").misses_done, true);

  // Serve: the page seeks to the proposed hit (4010); one step right to 4011 is still unanswered, then back.
  present();
  await press("ArrowRight"); present(); await press("ArrowLeft"); present();
  assert.strictEqual(page("currentFrame()"), 4010);
  await press("y"); await press("n"); await press("u"); await press("y");
  rally = last("rally:2");
  assert.deepStrictEqual(rally.serve, {hit_frame: 4010, x: 900, y: 650, checks: {
    below_waist: "yes", bounce_behind_line: "no", server_behind_line: "unclear", lands_in_box: "yes"}});
  assert.strictEqual(rally.start_frame, 4010);

  // End: the page seeks to the proposed end contact (4099); nudge back one, toggle cut, confirm.
  present();
  assert.strictEqual(page("currentFrame()"), 4099);
  await press("ArrowLeft"); present(); await press("c"); await press("Enter");
  rally = last("rally:2");
  assert.strictEqual(rally.end_frame, 4099);
  assert.strictEqual(rally.cut_before_end, true);
  await press("f"); await press("1");
  rally = last("rally:2");
  assert.strictEqual(rally.winner, "far");
  assert.strictEqual(rally.end_reason, "double_bounce");
  assert.strictEqual(rally.status, "done");

  // Rally 2 is dev shot 1: not a point.
  await press("z");
  assert.strictEqual(last("rally:1").status, "skipped");
  assert.strictEqual(page("currentRally()"), null);

  // Part 3: no tracked ball, so Y is ignored and H records "no ball".
  page("S.part = 3");
  const before = posted.length;
  await press("y");
  assert.strictEqual(posted.length, before);
  await press("h");
  assert.deepStrictEqual(last("ball:4100"), {answer: "no_ball"});

  await flush();
  console.log(`review flow ok: ${posted.length} answers posted`);
})().catch((err) => { console.error(err); process.exit(1); });
