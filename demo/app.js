"use strict";
// Demo page: a clip with the pipeline's overlay, the event table, the minimap and the scouting panel.
//
// Data per clip (written by scripts/build_demo.py; formats in demo/README.md):
//   data/<clip>/overlay.json, events.json, scouting.json.
// Frame numbers in overlay.json and in events.json's rows count from the clip's first frame
// (clip frame k = source frame source_start_frame + k). Pixels are source pixels (1920 x 1080);
// the canvas is drawn at that size and CSS scales it with the video.

// Session M: the web app's public link, set by scripts/go_live.py once every check of the live app passes. While it
// is empty the page shows nothing about the app; once set, the first screen has one line, "Try it on your own clip".
const LIVE_APP_URL = "";
// Session O: the footer's links to the method write-up and the deck; each is hidden while it is empty. Session P: the
// repository's README and docs/deck.pdf (scripts/final_links.py puts the deck there before the repository goes public).
const METHOD_URL = "https://github.com/Shridharpawar77/padel-ai-referee#readme";
const DECK_URL = "https://github.com/Shridharpawar77/padel-ai-referee/blob/main/docs/deck.pdf";

// Same rules and layout as the demo video (src/padel/viz/render.py); sizes here are source pixels,
// 1.5 x the video's 720p pixels.
const TRAIL_FRAMES = 10;             // ball positions kept in the trail (one third of a second)
const BADGE_FRAMES = 75;              // an event panel line stays about 2.5 s
const MAX_BADGES = 4;                 // lines in the event panel
const OLDER_LINE_ALPHA = 0.55;        // older panel lines are dimmed, so the newest (bottom) line reads as "now"
const RING_FRAMES = 30;               // the ring on a contact or a fitted landing point stays about 1 s
const SAMPLE_HOLD_FRAMES = 5;         // court and wall samples are every 10 frames: use one up to 5 frames away
const FLIGHT_HOLD_FRAMES = 15;        // a fitted flight stays drawn half a second after its last frame
// The event panel: bottom edge just above the sponsor boards. Of the spots in the video's x 12-380, y 440-620 this
// lowest one overlapped the fewest players and ball points.
// Session Q: off by default (the feed beside the video says the same, in full), and when switched on (Advanced) a
// box of fixed size whatever its text: bottom left, 30% of the video's width and 20% of its height, a small header and
// at most PANEL_MAX_LINES lines; a line too long for the box ends in "…" (its full words are in the feed). Before, the
// box grew with its text and covered up to 30-40% of the picture.
const EVENT_PANEL_DEFAULT = false;
const PANEL = { left: 18, bottom: 930, widthShare: 0.30, heightShare: 0.20, pad: 10, header: 30, headerFont: 20,
                line: 44, font: 24,                // a tag's line
                detail: 36, detailFont: 20,        // session K2: the serve's detail lines and the line before the serve
                textLeft: 42, textRight: 12 };     // the text starts after the marker and stops short of the box's edge
const PANEL_MAX_LINES = 3;
const MINIMAP_PX_PER_M = 20;          // 1.4 x session D's 14 px/m: 10 m x 20 m court -> 200 x 400 px
const MINIMAP_MARGIN_PX = 10;
const PLAYER_DOT_PX = 8;              // a player's filled dot (radius)
const BOUNCE_CROSS_PX = 4;            // a bounce cross's half-width: about half a player dot
const LANDING_RING_PX = 5;            // a fitted landing point's ring (radius)
const MAX_BOUNCES_SHOWN = 4;          // the minimap shows the last 4 bounces...
const BOUNCE_KEEP_FRAMES = 180;       // ...of the last 6 s (29.97 fps)...
const BOUNCE_FADE_FRAMES = 90;        // ...fading out over the last 3 s of that
const HEATMAP_PX_PER_CELL = 4;
// Session G's clean ball (padel.viz.ball_pieces; the video draws the same, src/padel/viz/render.py): one fitted
// trail per confirmed piece over the last 0.35 s, fading and tapering from about 6 px to 1 px; one ring where a
// detection sits on the trail; a floor ellipse at each floor bounce for about 1 s. Sizes in source pixels.
// Session H3's "track" drawing (padel.viz.ball_track) carries its own trail length and width in ball_clean.
const CLEAN_TRAIL_SECONDS = 0.35;
const CLEAN_TRAIL_WIDTH_PX = { newest: 6, oldest: 1 };
const CLEAN_RING_RADIUS_PX = 12;      // 24 px across: 1.5 to 2 times the ball (12 to 16 px across, mid-court)
const CLEAN_RING_WIDTH_PX = 3;
const BOUNCE_MARK_FRAMES = 30;        // a floor bounce's ellipse stays about 1 s...
const BOUNCE_MARK_FADE_FRAMES = 10;   // ...fading over its last third
// Side view: the court's length (0 to 20 m) across, height (0 to 8 m) up. Net 0.88 m at the centre and 0.92 m at
// the posts; back walls glass to 3 m, mesh to 4 m (configs/court.yaml).
const SIDE = { pxPerM: 38, left: 20, floor: 312, heightM: 8, backGlassM: 3, backMeshM: 4, netPostM: 0.92,
               netCentreM: 0.88 };
const SIDE_TRAIL_FRAMES = 45;         // the fitted path's trail: 1.5 s, fading
const SIDE_CONTACT_FRAMES = 60;       // a contact's marker stays 2 s
const SIDE_REJECTED_COLOUR = "#9a9a9a";
const SIDE_DASH = [7, 5];             // inferred arcs and the depth outline are dashed
// Session K3: the flights the side view and the 3D view draw at first: "v2", the whole-rally fit (version 2
// preview, not scored, overlay.json's side_view_v2), or "checked", session G's checked flights. Chosen on the dev
// clips 32, 80 and 30 (docs/decisions.md, session K3): the fit draws more of the rally with no more physics breaks.
const FLIGHTS_DEFAULT = "v2";
// Session L: the whole rally rebuilt (overlay.json "rebuild", scripts/v2_rebuild_block.py; display only). The video's
// ball path stays the tracked one by default; the rebuilt trail runs over the last REBUILD_TRAIL_SECONDS.
const BALL_PATH_DEFAULT = "tracked";
const REBUILD_TRAIL_SECONDS = 1.0;
const REBUILD_DASH = [12, 9];          // the rebuilt path where physics and the anchors filled it in (video)
const INFERRED_HIT_PX = 8;             // an inferred hit's open marker (side and 3D views)
const SIDE_HALF_SHADE = "rgba(255, 230, 0, 0.08)";   // the half of the court the ball is in, shaded faintly
const TURN_COLOUR = "#ffffff";        // a turn the fit found itself (no logged contact): a small open diamond
const TURN_DIAMOND_PX = 6;            // the diamond's half-height
const COURT = { width: 10, length: 20, net: 10, serviceNear: 3.05, serviceFar: 16.95 };
const TEAM_COLOURS = { team_A: "#ffb703", team_B: "#8ecae6" };
const SLOT_COLOURS = { near_left: "#ffd166", near_right: "#06d6a0", far_left: "#ef476f", far_right: "#a78bfa" };
const BOUNCE_COLOURS = { in: "#2ecc71", out: "#e74c3c", abstain: "#bbbbbb" };
const BALL_COLOUR = "#ffe600";
const RAW_BALL_COLOUR = "#ff8c00";
const WALL_COLOURS = { glass: "rgba(0, 220, 255, 0.8)", mesh: "rgba(255, 0, 200, 0.8)" };
// The event panel's marker before each line, by the row's kind.
const KIND_COLOURS = { bounce: "#ff6ec7", hit: BALL_COLOUR, wall: "#00d4ff", serve: "#b388ff", point: "#ffffff",
                       other: "#9e9e9e" };

// Session O: the page in plain words. Players are named by where they play in this rally (from the overlay's slots),
// events by what happened, and each call by the referee's own rule: called at 0.90 or above ("In · 0.94"), else its
// leaning, which session T words as "Likely in" (its number in a tooltip or an ⓘ), or "Can't tell" with no leaning.
// The numbers are the data's, unchanged.
const SIDE_WORDS = { near: "Near", far: "Far" };
const SURFACE_WHAT = { floor: "Bounce", racket: "Hit", glass: "Off the glass", mesh: "Off the fence", net: "Net",
                       player: "Off a player", other: "Unclear contact" };
const EVENT_WHAT = { serve: "Serve", found_serve: "Serve", server_bounce: "Server's bounce",
                     rally_start: "Rally log starts", rally_end: "Rally log ends", outcome: "Point" };
const DECISION_WORDS = { in: "In", out: "Out", yes: "Yes", no: "No", legal: "In", fault: "Fault", let: "Let",
                         near: "Near team wins", far: "Far team wins" };
const LEAN_WORDS = { in: "in", out: "out", yes: "yes", no: "no", legal: "in", fault: "fault",
                     "near wins": "near team", "far wins": "far team" };
const CHECK_WORDS = { double_bounce: "Double bounce", below_waist: "Hit below the waist",
                      bounce_behind_line: "Bounce behind the line", server_behind_line: "Server behind the line",
                      lands_in_box: "Lands in the box", serve: "Serve", rally_outcome: "Point" };
// A contact with no call shows how sure the pipeline is that it happened (its event p) in words: "Sure" from the
// referee's own 0.90, "Likely" from an even chance, "Unsure" below that. Display only: nothing is decided by these.
const SURE_P = 0.9;
const LIKELY_P = 0.5;
const POSTER_SUFFIX = ".jpg";          // scripts/export_site.py writes media/<clip>.jpg beside each clip's video

const state = { clip: null, overlay: null, events: null, scouting: null, frame: null, index: null, clips: [],
                people: new Map(), loopStarted: false, listFrame: null,
                // Session Q: the live feed's messages ({ frame, el }), how many are shown, whether it follows the
                // video, "Show all", and where the feed last scrolled itself (px).
                feed: { items: [], count: -1, follow: true, all: false, top: 0 },
                // Session Q: the page's own clips, the match shown on top ({ id, sample, title, facts, rallies,
                // clips }, or null), and whether the front's matches are built.
                demoClips: [], match: null, frontMatches: false };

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

// ------------------------------------------------------------------ indexes

// Look-ups by clip frame, built once per clip.
function buildIndex(overlay) {
  return {
    ball: new Map(overlay.ball.map(([frame, x, y, kind]) => [frame, { x, y, kind }])),
    players: new Map(overlay.players.map((entry) => [entry.frame, entry.players])),
    court: overlay.court,
    walls: overlay.walls,
    ring: new Map(((overlay.ball_clean || {}).ring || []).map(([frame, x, y, alpha]) => [frame, { x, y, alpha }])),
  };
}

// The sample nearest a frame, if it is at most SAMPLE_HOLD_FRAMES away (samples sorted by frame).
function nearestSample(samples, frame) {
  let best = null;
  for (const sample of samples) {
    if (Math.abs(sample.frame - frame) <= SAMPLE_HOLD_FRAMES &&
        (best === null || Math.abs(sample.frame - frame) < Math.abs(best.frame - frame))) {
      best = sample;
    }
  }
  return best;
}

// ------------------------------------------------------------------ frames

function clampFrame(frame) {
  return Math.min(Math.max(frame, 0), state.clip.n_frames - 1);
}

// mediaTime (requestVideoFrameCallback) is the shown frame's own timestamp, k / fps: round it.
function frameFromMediaTime(mediaTime) {
  return clampFrame(Math.round(mediaTime * state.clip.fps));
}

// currentTime can be anywhere inside the shown frame's interval [k / fps, (k + 1) / fps): floor it.
function frameFromCurrentTime(currentTime) {
  return clampFrame(Math.floor(currentTime * state.clip.fps));
}

function seekToFrame(frame) {
  const video = byId("video");
  video.pause();
  // Aim at the middle of the frame, so rounding never lands on its neighbour.
  video.currentTime = (clampFrame(frame) + 0.5) / state.clip.fps;
}

function showFrame(frame, force = false) {
  if (frame === state.frame && !force) {
    return;
  }
  state.frame = frame;
  const source = frame + state.clip.source_start_frame;
  byId("frame-readout").textContent =
    `clip frame ${frame} / ${state.clip.n_frames - 1} · source frame ${source} · ${(frame / state.clip.fps).toFixed(2)} s`;
  byId("scrub").value = String(frame);
  byId("time-readout").textContent =
    `${clock(frame / state.clip.fps)} / ${clock((state.clip.n_frames - 1) / state.clip.fps)}`;
  drawOverlay(frame);
  drawMinimap(frame);
  drawSideView(frame);
  drawView3d(frame);              // demo/view3d.js (session I); draws nothing while its panel is closed
  highlightRows(frame);
  updateFeed(frame);                // session Q: the live feed
}

function redraw() {
  if (state.frame !== null) {
    showFrame(state.frame, true);
  }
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
  video.addEventListener("play", () => { byId("play").textContent = "Pause"; });
  video.addEventListener("pause", () => { byId("play").textContent = "Play"; });
}

// ----------------------------------------------------------------- overlay

function playerColour(player) {
  const team = player.name ? player.name.slice(0, 6) : "";
  return TEAM_COLOURS[team] || SLOT_COLOURS[player.slot] || "#ffffff";
}

function drawCourtOverlay(ctx, frame) {
  const sample = nearestSample(state.index.court, frame);
  if (!sample) {
    return;
  }
  ctx.strokeStyle = "rgba(255, 255, 255, 0.75)";
  ctx.lineWidth = 3;
  for (const [x1, y1, x2, y2] of sample.lines) {
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
  }
}

function drawPolyline(ctx, points, closed) {
  ctx.beginPath();
  points.forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
  if (closed) {
    ctx.closePath();
  }
  ctx.stroke();
}

function drawWalls(ctx, frame) {
  const sample = nearestSample(state.index.walls, frame);
  if (!sample) {
    return;
  }
  ctx.lineWidth = 2;
  for (const panel of sample.panels) {
    ctx.strokeStyle = WALL_COLOURS[panel.material];
    drawPolyline(ctx, panel.px, true);
  }
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 4;
  drawPolyline(ctx, sample.net, false);
}

function drawPlayers(ctx, frame) {
  ctx.lineWidth = 3;
  ctx.font = "bold 26px system-ui, sans-serif";
  for (const player of state.index.players.get(frame) || []) {
    const [x1, y1, x2, y2] = player.box;
    const name = playerLabel(player);
    ctx.strokeStyle = playerColour(player);
    ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
    // A dark backing: the light team colour is unreadable over the white net tape and the glass.
    ctx.fillStyle = "rgba(0, 0, 0, 0.6)";
    ctx.fillRect(x1 - 3, y1 - 36, ctx.measureText(name).width + 8, 30);
    ctx.fillStyle = playerColour(player);
    ctx.fillText(name, x1, y1 - 12);
  }
}

function drawBall(ctx, frame) {
  for (let back = TRAIL_FRAMES; back >= 0; back -= 1) {
    const ball = state.index.ball.get(frame - back);
    if (!ball) {
      continue;
    }
    const colour = ball.kind === "raw" ? RAW_BALL_COLOUR : BALL_COLOUR;
    ctx.globalAlpha = 1 - back / (TRAIL_FRAMES + 1);
    ctx.beginPath();
    ctx.arc(ball.x, ball.y, back === 0 ? 11 : 6, 0, 2 * Math.PI);
    if (ball.kind === "interpolated" || ball.kind === "flight") {
      ctx.strokeStyle = colour;
      ctx.lineWidth = 3;
      ctx.stroke();                   // filled-in points are drawn hollow
    } else {
      ctx.fillStyle = colour;
      ctx.fill();
    }
  }
  ctx.globalAlpha = 1;
}

function drawFlights(ctx, frame) {
  ctx.strokeStyle = "rgba(120, 255, 120, 0.9)";
  ctx.lineWidth = 3;
  ctx.setLineDash([10, 8]);
  for (const flight of state.overlay.flights || []) {
    if (flight.first <= frame && frame <= flight.last + FLIGHT_HOLD_FRAMES) {
      drawPolyline(ctx, flight.points_px, false);
    }
  }
  ctx.setLineDash([]);
  for (const landing of state.overlay.landings || []) {
    if (landing.px && landing.frame <= frame && frame < landing.frame + RING_FRAMES) {
      ctx.strokeStyle = "#ffffff";
      ctx.beginPath();
      ctx.arc(landing.px[0], landing.px[1], 14, 0, 2 * Math.PI);
      ctx.stroke();
    }
  }
}

// Session G's clean ball, the default. Each shown piece's fitted curve over the last CLEAN_TRAIL_SECONDS,
// one stroke per piece (pieces end at contacts, so a bounce reads as a V), older parts fainter and thinner.
function drawCleanTrail(ctx, frame) {
  const clean = state.overlay.ball_clean;
  const trailFrames = Math.round((clean.trail_seconds || CLEAN_TRAIL_SECONDS) * state.clip.fps);
  const width = clean.trail_width_px ? { newest: clean.trail_width_px[0], oldest: clean.trail_width_px[1] }
    : CLEAN_TRAIL_WIDTH_PX;
  ctx.lineCap = "round";
  for (const piece of state.overlay.ball_clean.pieces) {
    if (!piece.curve || piece.curve[0][0] > frame || piece.curve[piece.curve.length - 1][0] <= frame - trailFrames) {
      continue;
    }
    for (let i = 1; i < piece.curve.length; i += 1) {
      const [f, x, y] = piece.curve[i];
      const age = frame - f;
      if (age < 0 || age >= trailFrames) {
        continue;
      }
      const fresh = 1 - age / trailFrames;
      ctx.globalAlpha = fresh;
      ctx.strokeStyle = BALL_COLOUR;
      ctx.lineWidth = width.oldest + (width.newest - width.oldest) * fresh;
      ctx.beginPath();
      ctx.moveTo(piece.curve[i - 1][1], piece.curve[i - 1][2]);
      ctx.lineTo(x, y);
      ctx.stroke();
    }
  }
  ctx.globalAlpha = 1;
  ctx.lineCap = "butt";
}

// The one ring at its strength for this frame (session I's "track" drawing: full, on a detection; G and H's
// "strict" drawing: dimmed then faded through a gap).
function drawCleanRing(ctx, frame) {
  const ring = state.index.ring.get(frame);
  if (!ring) {
    return;
  }
  ctx.globalAlpha = ring.alpha;
  ctx.strokeStyle = BALL_COLOUR;
  ctx.lineWidth = CLEAN_RING_WIDTH_PX;
  ctx.beginPath();
  ctx.arc(ring.x, ring.y, CLEAN_RING_RADIUS_PX, 0, 2 * Math.PI);
  ctx.stroke();
  ctx.globalAlpha = 1;
}

// A floor ellipse at each floor bounce of the rally log, in its call's colour, for about 1 s.
function drawBounceMarks(ctx, frame) {
  ctx.lineWidth = 3;
  for (const mark of state.overlay.ball_clean.bounces) {
    const age = frame - mark.frame;
    if (age < 0 || age >= BOUNCE_MARK_FRAMES) {
      continue;
    }
    ctx.globalAlpha = Math.min(1, (BOUNCE_MARK_FRAMES - age) / BOUNCE_MARK_FADE_FRAMES);
    ctx.strokeStyle = BOUNCE_COLOURS[mark.colour] || BOUNCE_COLOURS.abstain;
    drawPolyline(ctx, mark.px, true);
  }
  ctx.globalAlpha = 1;
}

// The ball layer: the clean ball by default; with "raw detections" ticked, the overlay as it was before session G
// (every per-frame point with its trail, the dashed 3D flights, landing rings and a ring at every contact).
function rawBall() {
  return byId("show-raw").checked || !state.overlay.ball_clean;
}

function drawBallLayer(ctx, frame) {
  if (rawBall()) {
    drawFlights(ctx, frame);
    drawBall(ctx, frame);
    return;
  }
  drawBounceMarks(ctx, frame);
  if (byId("ball-path").value === "rebuild" && state.overlay.rebuild) {
    drawRebuildTrail(ctx, frame);
  } else {
    drawCleanTrail(ctx, frame);
  }
  drawCleanRing(ctx, frame);
}

// Session L: the rebuilt path projected onto the video over the last REBUILD_TRAIL_SECONDS, solid where a detection
// supports it and dashed where physics filled it in, older parts fainter. The ring stays session I's.
function drawRebuildTrail(ctx, frame) {
  const block = state.overlay.rebuild;
  const trailFrames = Math.round(REBUILD_TRAIL_SECONDS * state.clip.fps);
  ctx.lineCap = "round";
  ctx.strokeStyle = BALL_COLOUR;
  for (let f = frame - trailFrames + 1; f <= frame; f += 1) {
    const k = f - block.first;
    if (k < 1 || k >= block.px.length || !block.px[k] || !block.px[k - 1]) {
      continue;
    }
    const fresh = 1 - (frame - f) / trailFrames;
    ctx.globalAlpha = fresh;
    ctx.lineWidth = CLEAN_TRAIL_WIDTH_PX.oldest + (CLEAN_TRAIL_WIDTH_PX.newest - CLEAN_TRAIL_WIDTH_PX.oldest) * fresh;
    ctx.setLineDash(block.solid[k] === 1 && block.solid[k - 1] === 1 ? [] : REBUILD_DASH);   // solid at both ends
    ctx.beginPath();
    ctx.moveTo(block.px[k - 1][0], block.px[k - 1][1]);
    ctx.lineTo(block.px[k][0], block.px[k][1]);
    ctx.stroke();
  }
  ctx.setLineDash([]);
  ctx.globalAlpha = 1;
  ctx.lineCap = "butt";
}

function kindColour(row) {
  return KIND_COLOURS[row.kind] || KIND_COLOURS.other;
}

// Session H3 (padel.viz.tags): a row's tag shows unless it is an untyped contact or merged into a burst's tag;
// "all contacts" shows every one again. Rows from before session H3 have no tag field and always show.
function tagShown(row) {
  return byId("show-all-tags").checked || !row.tag || row.tag === "shown";
}

// Rows whose line is in the event panel at this frame: the newest MAX_BADGES, oldest first (drawn top to bottom).
// Session J: the newest line sits on the panel's fixed bottom edge from its own frame. With the newest on top (before),
// a tag reached that edge only as older lines expired, a median 1.4 to 1.8 s after its contact on the eval clips,
// which read as tags arriving late.
function liveBadges(frame) {
  return state.events.rows
    .filter((row) => row.badge && tagShown(row) && row.frame <= frame && frame < row.frame + BADGE_FRAMES)
    .slice(-MAX_BADGES);
}

// The header says once, for every line, that the leanings are uncalibrated.
function panelHeader() {
  return state.events.calibrated ? "Event log" : "Event log · uncalibrated";
}

// The live stats line at the top of the feed (session Q; before, at the top of the video's event panel):
// "Rally 1 · 0:12 · hits: far team 4, near team 3 · bounces: 4 near, 2 far",
// or null outside every rally. The counts come from events.json's rally_stats (counted at build time from the same
// rally log as the rows); only the clock is here. Session P: the teams by where they play in this rally, as the event
// list names them (the rendered reels keep padel.viz.events_data.stats_line's "hits A 4, B 3").
function statsLine(frame) {
  const stats = state.events.rally_stats;
  const rally = stats ? stats.rallies.find((r) => r.start <= frame && frame < r.end) : undefined;
  if (!rally) {
    return null;
  }
  const done = rally.steps.filter((step) => step.frame <= frame);
  const hits = done.length ? done[done.length - 1].hits : { A: 0, B: 0, "?": 0 };
  const bounces = done.length ? done[done.length - 1].bounces : { near: 0, far: 0 };
  const seconds = Math.floor((frame - rally.start) / stats.fps);
  const clock = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
  const teams = `hits: ${teamWords("A")} ${hits.A}, ${teamWords("B")} ${hits.B}` +
    (hits["?"] ? `, unknown ${hits["?"]}` : "");
  return `Rally ${rally.rally} · ${clock} · ${teams} · bounces: ${bounces.near} near, ${bounces.far} far`;
}

// "far team" or "near team": where team A (letter "A") or B plays in this rally; "team A" if the overlay does not say.
function teamWords(letter) {
  const side = teamSide(letter);
  return side ? `${side} team` : `team ${letter}`;
}

// The panel's lines under its header and stats: each live tag (marker and badge), with the serve's block of details
// under the serve's own line (session K2, events.json "serve_block"); before the clip's first tag, its one line
// ("before_first_tag") instead of nothing. Each line: { text, colour (the marker's, null for a detail line),
// alpha, detail }.
// Session P: every line in the event list's plain words (panelText, servePanelLines, plainTimes); the data's own
// badges and lines stay in Advanced's full event log, and the rendered reels keep them.
// Session L: before the rally log's start, the header line of the play the log leaves out (events.json
// "before_log") replaces K2's line and sits above that play's tags.
function panelLines(frame) {
  const live = liveBadges(frame);
  const newest = live.length ? live[live.length - 1].frame : null;
  const beforeLog = state.events.before_log;
  const before = state.events.before_first_tag;
  if (!beforeLog && live.length === 0 && before && frame < before.until) {
    return [{ text: plainTimes(before.text), colour: KIND_COLOURS.other, alpha: 1, detail: true }];
  }
  const lines = beforeLog && frame < beforeLog.until ?
    [{ text: plainTimes(beforeLog.text), colour: KIND_COLOURS.other, alpha: 1, detail: true }] : [];
  for (const row of live) {
    const alpha = row.frame === newest ? 1 : OLDER_LINE_ALPHA;
    lines.push({ text: panelText(row), colour: kindColour(row), alpha, detail: false });
    const block = serveBlockOf(row);
    if (block) {
      lines.push(...servePanelLines(block).map((text) => ({ text, colour: null, alpha, detail: true })));
    }
  }
  return lines;
}

// The serve block of a row: the logged serve's (K2's, with session L's line), or a serve the log does not have
// (session L, its own block); null for any other row.
function serveBlockOf(row) {
  if (row.event === "serve") {
    return state.events.serve_block || null;
  }
  return row.event === "found_serve" ? row.serve_block : null;
}

// Rows of the rally log itself (and K2's server's bounce): not session L's rows before the log, which show only in
// the panel and the event list.
function logRows() {
  return state.events.rows.filter((row) => !row.before_log);
}

function panelFont(line) {
  return `${line.detail ? PANEL.detailFont : PANEL.font}px system-ui, sans-serif`;
}

// Session Q: the panel's box in canvas (source) pixels, the same on every frame whatever its text.
function panelBox() {
  const width = Math.round(PANEL.widthShare * state.clip.width);
  const height = Math.round(PANEL.heightShare * state.clip.height);
  return { left: PANEL.left, top: PANEL.bottom - height, width, height };
}

// A line cut to maxWidth (px, at the context's font) with "…" at its end; the text as it is when it fits.
function fitText(ctx, text, maxWidth) {
  if (ctx.measureText(text).width <= maxWidth) {
    return text;
  }
  let end = text.length;
  while (end > 0 && ctx.measureText(`${text.slice(0, end).trimEnd()}…`).width > maxWidth) {
    end -= 1;
  }
  return `${text.slice(0, end).trimEnd()}…`;
}

// Session Q: which of panelLines the box shows, at most PANEL_MAX_LINES, in their order: first the newest tags' own
// lines (full strength, not a detail line; a serve and a hit can share a frame), then the newest details in order
// (the serve's lines under it, the line before the log), then older tags, newest first.
function shownPanelLines(frame) {
  const lines = panelLines(frame);
  const rank = (i) => (!lines[i].detail && lines[i].alpha === 1 ? 0 : lines[i].alpha === 1 ? 1 : 2);
  const picked = [...lines.keys()].sort((a, b) => rank(a) - rank(b) || (rank(a) === 1 ? a - b : b - a))
    .slice(0, PANEL_MAX_LINES).sort((a, b) => a - b);
  return picked.map((i) => lines[i]);
}

// The panel as drawn: its box, and each shown line's text (cut to fit), font, marker and baseline, the newest at the
// bottom. Pure layout, so the page test can check every frame stays inside the box.
function panelLayout(ctx, frame) {
  const lines = shownPanelLines(frame);
  if (lines.length === 0) {
    return null;
  }
  const box = panelBox();
  const heights = lines.map((line) => (line.detail ? PANEL.detail : PANEL.line));
  let slotTop = box.top + box.height - PANEL.pad - heights.reduce((a, b) => a + b, 0);
  const rows = lines.map((line, i) => {
    ctx.font = panelFont(line);
    const row = { ...line, words: line.text, text: fitText(ctx, line.text, box.width - PANEL.textLeft - PANEL.textRight),
                  font: ctx.font, top: slotTop, height: heights[i], x: box.left + PANEL.textLeft,
                  baseline: slotTop + heights[i] - (line.detail ? 9 : 13) };
    slotTop += heights[i];
    return row;
  });
  return { box, rows };
}

// The event panel: a fixed box with the header and up to PANEL_MAX_LINES lines (shownPanelLines), newest at the
// bottom and full strength, older ones dimmed, each after its kind's marker; nothing when there is no line.
function drawEventPanel(ctx, frame) {
  const layout = panelLayout(ctx, frame);
  if (!layout) {
    return;
  }
  const { box, rows } = layout;
  ctx.fillStyle = "rgba(0, 0, 0, 0.6)";
  ctx.fillRect(box.left, box.top, box.width, box.height);
  ctx.font = `${PANEL.headerFont}px system-ui, sans-serif`;
  ctx.fillStyle = "#c8c8c8";
  ctx.fillText(panelHeader(), box.left + 12, box.top + PANEL.pad + 20);
  for (const row of rows) {
    ctx.globalAlpha = row.alpha;
    if (row.colour) {
      ctx.fillStyle = row.colour;
      ctx.beginPath();
      ctx.arc(box.left + 21, row.top + row.height / 2 - 1, row.detail ? 7 : 9, 0, 2 * Math.PI);
      ctx.fill();
    }
    ctx.font = row.font;
    ctx.fillStyle = row.detail ? "#dddddd" : "#ffffff";
    ctx.fillText(row.text, row.x, row.baseline);
  }
  ctx.globalAlpha = 1;
}

// A ring in the kind's colour at the pixel position of each badged row of the last RING_FRAMES.
function drawContactRings(ctx, frame) {
  ctx.lineWidth = 3;
  for (const row of logRows()) {
    if (row.badge && tagShown(row) && row.position_px && row.frame <= frame && frame < row.frame + RING_FRAMES) {
      ctx.strokeStyle = kindColour(row);
      ctx.beginPath();
      ctx.arc(row.position_px[0], row.position_px[1], 22, 0, 2 * Math.PI);
      ctx.stroke();
    }
  }
}

function drawOverlay(frame) {
  const canvas = byId("overlay");
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (byId("show-court").checked) {
    drawCourtOverlay(ctx, frame);
  }
  if (byId("show-walls").checked) {
    drawWalls(ctx, frame);
  }
  if (byId("show-players").checked) {
    drawPlayers(ctx, frame);
  }
  if (byId("show-ball").checked) {
    drawBallLayer(ctx, frame);
  }
  if (byId("show-badges").checked) {
    if (rawBall()) {
      drawContactRings(ctx, frame);
    }
    drawEventPanel(ctx, frame);
  }
}

// ----------------------------------------------------------------- minimap

function courtToMinimap(x, y) {
  // Near end (y = 0) at the bottom, as the main camera sees the court.
  return [MINIMAP_MARGIN_PX + x * MINIMAP_PX_PER_M,
          MINIMAP_MARGIN_PX + (COURT.length - y) * MINIMAP_PX_PER_M];
}

function drawMinimapCourt(ctx) {
  const lines = [
    [0, 0, COURT.width, 0], [0, COURT.length, COURT.width, COURT.length],
    [0, 0, 0, COURT.length], [COURT.width, 0, COURT.width, COURT.length],
    [0, COURT.serviceNear, COURT.width, COURT.serviceNear], [0, COURT.serviceFar, COURT.width, COURT.serviceFar],
    [COURT.width / 2, COURT.serviceNear, COURT.width / 2, COURT.serviceFar],
  ];
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 1;
  for (const [x1, y1, x2, y2] of lines) {
    drawPolyline(ctx, [courtToMinimap(x1, y1), courtToMinimap(x2, y2)], false);
  }
  ctx.lineWidth = 3;
  drawPolyline(ctx, [courtToMinimap(0, COURT.net), courtToMinimap(COURT.width, COURT.net)], false);
}

function dot(ctx, [x, y], radius, colour, hollow = false) {
  ctx.beginPath();
  ctx.arc(...courtToMinimap(x, y), radius, 0, 2 * Math.PI);
  if (hollow) {
    ctx.strokeStyle = colour;
    ctx.lineWidth = 2;
    ctx.stroke();
  } else {
    ctx.fillStyle = colour;
    ctx.fill();
  }
}

// A small diagonal cross (x) on a court point: the minimap's bounce marker.
function cross(ctx, [x, y], colour) {
  const [cx, cy] = courtToMinimap(x, y);
  ctx.strokeStyle = colour;
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(cx - BOUNCE_CROSS_PX, cy - BOUNCE_CROSS_PX);
  ctx.lineTo(cx + BOUNCE_CROSS_PX, cy + BOUNCE_CROSS_PX);
  ctx.moveTo(cx - BOUNCE_CROSS_PX, cy + BOUNCE_CROSS_PX);
  ctx.lineTo(cx + BOUNCE_CROSS_PX, cy - BOUNCE_CROSS_PX);
  ctx.stroke();
}

// The markers shown at a clip frame, each as [item, opacity]: the newest MAX_BOUNCES_SHOWN of those in the
// last BOUNCE_KEEP_FRAMES, each fading out over its last BOUNCE_FADE_FRAMES, so old bounces leave.
function recentMarkers(items, frame) {
  const past = items.filter((item) => frame - BOUNCE_KEEP_FRAMES < item.frame && item.frame <= frame)
    .sort((a, b) => a.frame - b.frame);
  return past.slice(-MAX_BOUNCES_SHOWN)
    .map((item) => [item, Math.min(1, (BOUNCE_KEEP_FRAMES - (frame - item.frame)) / BOUNCE_FADE_FRAMES)]);
}

// Players now (filled dots; only those the build marked "shown"), then recent bounces (crosses by call)
// and C3's fitted landing points (rings) on top, so a bounce under a player's dot stays visible.
function drawMinimap(frame) {
  const canvas = byId("minimap");
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  drawMinimapCourt(ctx);
  for (const player of state.index.players.get(frame) || []) {
    if (player.minimap === "shown") {
      dot(ctx, player.foot_m, PLAYER_DOT_PX, playerColour(player));
    }
  }
  const bounces = logRows().filter((row) => row.minimap && row.court_m);
  for (const [row, opacity] of recentMarkers(bounces, frame)) {
    ctx.globalAlpha = opacity;
    cross(ctx, row.court_m, BOUNCE_COLOURS[row.minimap]);
  }
  for (const [landing, opacity] of recentMarkers(state.overlay.landings || [], frame)) {
    ctx.globalAlpha = opacity;
    dot(ctx, landing.court_m, LANDING_RING_PX, "#ffffff", true);
  }
  ctx.globalAlpha = 1;
}

// --------------------------------------------------------------- side view

// Court length y (m) and height z (m) to side-view pixels: the camera's (near) end on the left.
function sideXY(y, z) {
  return [SIDE.left + y * SIDE.pxPerM, SIDE.floor - z * SIDE.pxPerM];
}

// A marker at a side-view point (y, z in metres): filled for the ball, hollow for a contact.
function sideDot(ctx, [y, z], radius, colour, hollow = false) {
  ctx.beginPath();
  ctx.arc(...sideXY(y, z), radius, 0, 2 * Math.PI);
  if (hollow) {
    ctx.strokeStyle = colour;
    ctx.lineWidth = 3;
    ctx.stroke();
  } else {
    ctx.fillStyle = colour;
    ctx.fill();
  }
}

function sideLine(ctx, from, to, colour, width) {
  ctx.strokeStyle = colour;
  ctx.lineWidth = width;
  ctx.beginPath();
  ctx.moveTo(...sideXY(...from));
  ctx.lineTo(...sideXY(...to));
  ctx.stroke();
}

// The floor with the service lines (6.95 m either side of the net), the net (0.92 m at the posts, the tape
// 0.88 m at the centre), and each back wall: glass to 3 m, mesh from 3 to 4 m (configs/court.yaml).
function drawSideCourt(ctx, canvas) {
  ctx.fillStyle = "#14213d";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  sideLine(ctx, [0, 0], [COURT.length, 0], "#ffffff", 2);
  for (const y of [COURT.serviceNear, COURT.serviceFar]) {
    sideLine(ctx, [y, 0], [y, 0.12], "#ffffff", 2);
  }
  sideLine(ctx, [COURT.net, 0], [COURT.net, SIDE.netPostM], "#888888", 2);
  sideLine(ctx, [COURT.net - 0.25, SIDE.netCentreM], [COURT.net + 0.25, SIDE.netCentreM], "#ffffff", 3);
  for (const y of [0, COURT.length]) {
    sideLine(ctx, [y, 0], [y, SIDE.backGlassM], WALL_COLOURS.glass, 4);
    sideLine(ctx, [y, SIDE.backGlassM], [y, SIDE.backMeshM], WALL_COLOURS.mesh, 4);
  }
  ctx.fillStyle = "#bbbbbb";
  ctx.font = "13px sans-serif";
  ctx.fillText("near (camera end)", SIDE.left + 4, SIDE.floor + 16);
  ctx.fillText("net", sideXY(COURT.net, 0)[0] - 9, SIDE.floor + 16);
  ctx.fillText("far", sideXY(COURT.length, 0)[0] - 22, SIDE.floor + 16);
  for (const y of [COURT.serviceNear, COURT.serviceFar]) {      // above the floor: "near (camera end)" is below
    ctx.fillText("service line", sideXY(y, 0)[0] - 34, sideXY(y, 0.15)[1] - 4);
  }
  for (const z of [2, 4, 6, 8]) {
    ctx.fillText(`${z} m`, sideXY(COURT.length, z)[0] + 6, sideXY(0, z)[1] + 4);
  }
}

// Did flight i pass every physics check (padel.viz.side_view)? Data built before session G has no checks.
function flightPassed(i) {
  const sideView = state.overlay.side_view;
  return !sideView || sideView.checks[i].failed.length === 0;
}

// Session K3: "v2" when the switch asks for the whole-rally fit and this clip has it, else "checked"; session L:
// "rebuild" for the whole rally rebuilt, where the clip has it.
function flightsMode() {
  const wanted = byId("flights-source").value;
  if (wanted === "rebuild" && state.overlay.rebuild) {
    return "rebuild";
  }
  return state.overlay.side_view_v2 && wanted === "v2" ? "v2" : "checked";
}

// Session L: the rebuilt path cut into runs of solid (a detection supports it) and dashed frames, each run a path
// {first, last, points_m}; a dashed run starts at its solid neighbour's last point so the line does not break.
function rebuildRuns() {
  const block = state.overlay.rebuild;
  const runs = [];
  block.points_m.forEach((point, k) => {
    if (!point) {
      return;
    }
    const solid = block.solid[k] === 1;
    const last = runs[runs.length - 1];
    if (last && last.solid === solid && last.last === block.first + k - 1) {
      last.points_m.push(point);
      last.last += 1;
    } else {
      const previous = k > 0 ? block.points_m[k - 1] : null;
      const start = !solid && previous ? [previous] : [];
      runs.push({ solid, first: block.first + k - start.length, last: block.first + k, points_m: [...start, point] });
    }
  });
  return runs;
}

// The rebuilt path's point (m) at a clip frame, solid or dashed; null outside it.
function rebuildPoint(frame) {
  const block = state.overlay.rebuild;
  const k = frame - block.first;
  return k >= 0 && k < block.points_m.length ? block.points_m[k] : null;
}

// The paths the side view and the 3D view draw, for the switch's choice; each has first, last and points_m (one
// [x, y, z] in metres per frame from first). solid: checked flights that passed every check (with their label
// and mid-air mark), or the fit's drawn flights plus the checked pieces where the fit has no flight; dashed:
// inferred arcs (no detections); rejected: hidden flights, each with `why`, the checks it failed.
function sidePaths() {
  if (flightsMode() === "rebuild") {
    const runs = rebuildRuns();
    return { solid: runs.filter((r) => r.solid), dashed: runs.filter((r) => !r.solid), rejected: [] };
  }
  if (flightsMode() === "v2") {
    const v2 = state.overlay.side_view_v2;
    return {
      solid: [...v2.flights.filter((f) => f.drawn), ...v2.fill.filter((p) => !p.dashed)],
      dashed: v2.fill.filter((p) => p.dashed),
      rejected: v2.flights.filter((f) => !f.drawn).map((f) => ({ ...f, why: f.failed.join(", ") })),
    };
  }
  const sideView = state.overlay.side_view;
  const flights = (state.overlay.flights || []).map((f, i) => ({ ...f, passed: flightPassed(i),
    midair: Boolean(sideView && sideView.checks[i].midair_start),
    why: sideView ? sideView.checks[i].failed.join(", ") : "" }));
  return {
    solid: flights.filter((f) => f.points_m && f.passed),
    dashed: sideView ? sideView.inferred : [],
    rejected: flights.filter((f) => f.points_m && !f.passed),
  };
}

// The ball's point (m) at a frame on a solid path, or null where none covers the frame.
function ballNowPoint(paths, frame) {
  if (flightsMode() === "rebuild") {          // session L: on the rebuilt path in every frame, solid or dashed
    return rebuildPoint(frame);
  }
  const path = paths.solid.find((p) => p.first <= frame && frame <= p.last);
  return path ? path.points_m[frame - path.first] : null;
}

// Where a contact sits in the side view: its 3D point if the log has one, a floor bounce on the floor,
// else a solid path at that frame; null when nothing places it.
function sideContactPoint(row, paths) {
  if (row.court_m && row.court_m.length === 3) {
    return [row.court_m[1], row.court_m[2]];
  }
  if (row.court_m && row.surface === "floor") {
    return [row.court_m[1], 0];
  }
  const point = ballNowPoint(paths, row.frame);
  return point ? point.slice(1) : null;
}

// A small open diamond centred on a canvas point (px).
function diamondPx(ctx, [x, y], radius, colour) {
  ctx.strokeStyle = colour;
  ctx.lineWidth = 2;
  drawPolyline(ctx, [[x, y - radius], [x + radius, y], [x, y + radius], [x - radius, y]], true);
}

// The fit's own turns (version 2 only) of the last SIDE_CONTACT_FRAMES, fading as the contacts do, through
// `project` (a court point in metres to canvas pixels, or null).
function drawTurns(ctx, frame, project) {
  if (flightsMode() !== "v2") {
    return;
  }
  for (const turn of state.overlay.side_view_v2.turns) {
    const at = turn.drawn && turn.frame <= frame && frame - turn.frame < SIDE_CONTACT_FRAMES ? project(turn.point_m)
      : null;
    if (at) {
      ctx.globalAlpha = 1 - (frame - turn.frame) / SIDE_CONTACT_FRAMES;
      diamondPx(ctx, at, TURN_DIAMOND_PX, TURN_COLOUR);
    }
  }
  ctx.globalAlpha = 1;
}

// A path (one [x, y, z] point per frame from `first`) up to the current frame, as one polyline whose opacity
// fades once the path has ended; for the rejected flights, the inferred arcs and the depth outline.
function drawSidePolyline(ctx, points, first, frame, colour, width, dash) {
  const upTo = Math.min(frame - first, points.length - 1);
  if (upTo < 1) {
    return;
  }
  ctx.globalAlpha = Math.max(0.1, 1 - Math.max(0, frame - first - (points.length - 1)) / SIDE_TRAIL_FRAMES);
  ctx.strokeStyle = colour;
  ctx.lineWidth = width;
  ctx.setLineDash(dash);
  drawPolyline(ctx, points.slice(0, upTo + 1).map((p) => sideXY(p[1], p[2])), false);
  ctx.setLineDash([]);
  ctx.globalAlpha = 1;
}

// One edge of the depth uncertainty: each point moved `metres` along the camera's line of sight through it.
function depthEdge(points, camera, metres) {
  return points.map((p) => {
    const ray = [p[0] - camera[0], p[1] - camera[1], p[2] - camera[2]];
    const length = Math.hypot(...ray);
    return p.map((v, k) => v + metres * ray[k] / length);
  });
}

function sideVisible(path, frame) {
  return frame >= path.first && frame <= path.last + SIDE_TRAIL_FRAMES;
}

// Solid paths: a crisp 2 px line, its trail fading (the ball's dot is drawBallNow's); with "show uncertainty", a
// faint dashed outline as wide as the depth uncertainty along the camera's line of sight.
function drawSideFlights(ctx, frame, paths) {
  const sideView = state.overlay.side_view;
  for (const flight of paths.solid) {
    if (!sideVisible(flight, frame)) {
      continue;
    }
    if (byId("show-uncertainty").checked && sideView && sideView.camera_m) {
      for (const sign of [-0.5, 0.5]) {
        const edge = depthEdge(flight.points_m, sideView.camera_m, sign * sideView.depth_band_m);
        drawSidePolyline(ctx, edge, flight.first, frame, "rgba(255, 230, 0, 0.45)", 1, SIDE_DASH);
      }
    }
    const upTo = Math.min(frame, flight.last) - flight.first;
    for (let k = Math.max(1, upTo - SIDE_TRAIL_FRAMES); k <= upTo; k += 1) {
      const age = frame - (flight.first + k);
      ctx.globalAlpha = Math.max(0.1, 1 - age / SIDE_TRAIL_FRAMES);
      sideLine(ctx, flight.points_m[k - 1].slice(1), flight.points_m[k].slice(1), BALL_COLOUR, 2);
    }
    ctx.globalAlpha = 1;
    // Session H: a flight the tracker picked up mid-air (not at a logged contact) gets a small hollow circle
    // at its first point.
    if (flight.midair) {
      sideDot(ctx, flight.points_m[0].slice(1), 5, BALL_COLOUR, true);
    }
  }
}

// Rejected paths, only with "show rejected flights": grey, each labelled with the checks it failed.
// Inferred arcs between contacts the track lost: dashed, labelled "inferred, no detections".
function drawSideOthers(ctx, canvas, frame, paths) {
  if (byId("show-rejected").checked) {
    for (const flight of paths.rejected) {
      if (sideVisible(flight, frame)) {
        drawSidePolyline(ctx, flight.points_m, flight.first, frame, SIDE_REJECTED_COLOUR, 2, []);
        sideText(ctx, canvas, flight.why, flight.points_m, SIDE_REJECTED_COLOUR);
      }
    }
  }
  for (const arc of paths.dashed) {
    if (sideVisible(arc, frame)) {
      drawSidePolyline(ctx, arc.points_m, arc.first, frame, BALL_COLOUR, 2, SIDE_DASH);
      if (flightsMode() !== "rebuild") {      // the rebuilt view's caption says what dashed means
        sideText(ctx, canvas, "inferred, no detections", arc.points_m, BALL_COLOUR);
      }
    }
  }
}

// A label above a path's highest point, kept inside the canvas.
function sideText(ctx, canvas, text, points, colour) {
  const top = points.reduce((best, p) => (p[2] > best[2] ? p : best), points[0]);
  const [x, y] = sideXY(top[1], top[2]);
  ctx.font = "13px sans-serif";
  ctx.fillStyle = colour;
  const width = ctx.measureText(text).width;
  ctx.fillText(text, Math.min(Math.max(x - width / 2, 4), canvas.width - width - 4), Math.max(y - 12, 14));
}

// Each drawn flight's numbers above its highest point: the speed just after the contact that started it and
// the height, or "uncertain" where the fit's own uncertainty is 15% or more (padel.viz.overlay_data).
function drawSideLabels(ctx, canvas, frame, paths) {
  ctx.fillStyle = "#ffffff";
  ctx.font = "13px sans-serif";
  if (flightsMode() === "rebuild") {
    drawShotLabels(ctx, canvas, frame);
    return;
  }
  for (const flight of paths.solid) {          // the fit's flights carry no label: only the checked ones do
    if (!flight.label || !sideVisible(flight, frame)) {
      continue;
    }
    const [x, y] = sideXY(...flight.points_m[flight.apex_index].slice(1));
    const width = ctx.measureText(flight.label).width;
    const left = Math.min(Math.max(x - width / 2, 4), canvas.width - width - 4);
    ctx.fillText(flight.label, left, Math.max(y - 12, 14));
  }
}

// Session L: each shot's speed off the racket and peak height above its apex, from its hit until 2 s after the apex.
function drawShotLabels(ctx, canvas, frame) {
  for (const shot of state.overlay.rebuild.shots) {
    const apex = shot.apex_frame === null ? null : rebuildPoint(shot.apex_frame);
    if (!apex || frame < shot.frame || frame > shot.apex_frame + SIDE_CONTACT_FRAMES) {
      continue;
    }
    const text = [shot.speed_kmh === null ? null : `${shot.speed_kmh} km/h`, `${shot.peak_m} m`].filter(Boolean)
      .join(" · ");
    const [x, y] = sideXY(apex[1], apex[2]);
    const width = ctx.measureText(text).width;
    ctx.fillText(text, Math.min(Math.max(x - width / 2, 4), canvas.width - width - 4), Math.max(y - 12, 14));
  }
}

// Session L: the inferred hits of the last SIDE_CONTACT_FRAMES at their point on the rebuilt path, with a fading
// alpha: [point m, alpha] pairs, for the side view and the 3D view (open markers).
function recentInferredHits(frame) {
  if (flightsMode() !== "rebuild") {
    return [];
  }
  return state.overlay.rebuild.hits
    .filter((hit) => hit.inferred && hit.point_m && hit.frame <= frame && frame - hit.frame < SIDE_CONTACT_FRAMES)
    .map((hit) => [hit.point_m, 1 - (frame - hit.frame) / SIDE_CONTACT_FRAMES]);
}

// Session K3: where the ball is now. The half of the court its point is in, shaded faintly (call before the
// paths, so they draw over it); returns that point (m) or null.
function shadeBallHalf(ctx, paths, frame) {
  const point = ballNowPoint(paths, frame);
  if (point) {
    const [from, to] = point[1] < COURT.net ? [0, COURT.net] : [COURT.net, COURT.length];
    const [left, top] = sideXY(from, SIDE.heightM);
    const [right, bottom] = sideXY(to, 0);
    ctx.fillStyle = SIDE_HALF_SHADE;
    ctx.fillRect(left, top, right - left, bottom - top);
  }
  return point;
}

// The ball's dot at its point now, and the label "ball: near court", "ball: far court" or "ball: not tracked
// here" (no solid path at this frame) at the top left.
function drawBallNow(ctx, point) {
  if (point) {
    sideDot(ctx, point.slice(1), 6, BALL_COLOUR);
  }
  const text = point ? `ball: ${point[1] < COURT.net ? "near" : "far"} court` : "ball: not tracked here";
  ctx.font = "bold 13px sans-serif";
  ctx.fillStyle = point ? BALL_COLOUR : "#bbbbbb";
  ctx.fillText(text, SIDE.left + 4, 18);
}

function pxText(value) {
  return value === null ? "n/a" : `${value} px`;
}

// Session K3: the caption for the whole-rally fit, with this clip's numbers (scripts/v2_page_block.py).
function v2Caption(block) {
  const { v2, checked } = block.counts;
  const why = Object.entries(v2.rejected_by_check).map(([check, n]) => `${check} ${n}`).join(", ");
  const fill = v2.frames_from_checked ? `, ${v2.frames_from_checked} of them from the checked flights where the ` +
    "fit has no flight" : "";
  return "Version 2 preview: one physics model for the whole rally, anchored at its contacts, with the net and " +
    "the walls as limits. Not scored. Its path sits a median " + pxText(v2.rms_px.median) + " from the " +
    `detections (checked flights: ${pxText(checked.rms_px.median)}); heights are uncertain by about half a metre.` +
    (block.finished ? "" : " The fit covers part of this rally.") +
    ` This clip: ${v2.drawn} of ${v2.flights} flights of the fit drawn (every physics check passed, and within ` +
    `${block.rms_bound_px} px of their detections), ${v2.frames_drawn} frames of path, ` +
    `${Math.round(100 * v2.share)}% of the rally (checked flights: ${Math.round(100 * checked.share)}%)${fill}; ` +
    `${v2.flights - v2.drawn} hidden (${why}; a flight can fail more than one).`;
}

// Session L: the rebuilt view's caption (the brief's words), N from the dev hold-out runs, and this clip's counts.
function rebuildCaption(block) {
  const c = block.counts;
  return "Version 2 preview: each shot runs from the hitter's racket to the next contact, under gravity and drag, " +
    "through the detections. Dashed where the camera lost the ball and physics fills in: on dev, the dashed path " +
    `sits a median ${pxText(block.caption_px)} from detections we hid from it. Not scored. Heights are uncertain by ` +
    "about half a metre, and a high ball's position along the court by up to a few metres. " +
    `This clip: ${c.solid} frames solid, ${c.dashed} dashed (of ${c.frames} from the rally's first event to its last); ` +
    `${c.hits} hits at the hitter's hand, ${c.hits_inferred} of them inferred by padel's logic (open circles).`;
}

// The caption under the side view: this clip's counts of drawn, hidden (by check) and inferred paths.
function sideCaption(overlay) {
  const sideView = overlay.side_view;
  if (flightsMode() === "rebuild") {
    return rebuildCaption(overlay.rebuild);
  }
  if (flightsMode() === "v2") {
    return v2Caption(overlay.side_view_v2);
  }
  if (!sideView) {
    return "";
  }
  const counts = sideView.counts;
  const why = Object.entries(counts.hidden_by_check).map(([check, n]) => `${check} ${n}`).join(", ");
  const midair = counts.drawn_midair ? `, ${counts.drawn_midair} of them picked up mid-air (hollow circle)` : "";
  return `This clip: ${counts.drawn} of ${counts.flights} fitted flights drawn solid (they passed every check${midair}); ` +
    `${counts.hidden} hidden${why ? ` (${why}; a flight can fail more than one)` : ""}; ${counts.inferred} ` +
    `inferred arc${counts.inferred === 1 ? "" : "s"} dashed (${counts.inferred_rejected} more failed the checks ` +
    "and are not drawn).";
}

function drawSideView(frame) {
  const canvas = byId("sideview");
  if (!canvas) {
    return;
  }
  const ctx = canvas.getContext("2d");
  const paths = sidePaths();
  drawSideCourt(ctx, canvas);
  const now = shadeBallHalf(ctx, paths, frame);
  drawSideOthers(ctx, canvas, frame, paths);
  drawSideFlights(ctx, frame, paths);
  drawSideLabels(ctx, canvas, frame, paths);
  drawTurns(ctx, frame, (p) => sideXY(p[1], p[2]));
  for (const [point, alpha] of recentInferredHits(frame)) {
    ctx.globalAlpha = alpha;
    sideDot(ctx, point.slice(1), INFERRED_HIT_PX, KIND_COLOURS.hit, true);
  }
  ctx.globalAlpha = 1;
  for (const row of logRows()) {
    if (["bounce", "hit", "wall"].includes(row.kind) && row.frame <= frame && frame - row.frame < SIDE_CONTACT_FRAMES) {
      const point = sideContactPoint(row, paths);
      if (point) {
        ctx.globalAlpha = 1 - (frame - row.frame) / SIDE_CONTACT_FRAMES;
        sideDot(ctx, point, 7, kindColour(row), true);
      }
    }
  }
  ctx.globalAlpha = 1;
  drawBallNow(ctx, now);
}

// Session K3: the side view's caption and rejected count for the switch's choice; the switch's fit option is
// off for a clip without the fit.
function updateSideTexts() {
  const overlay = state.overlay;
  byId("flights-v2-option").disabled = !overlay.side_view_v2;
  byId("flights-rebuild-option").disabled = !overlay.rebuild;
  byId("ball-path-rebuild-option").disabled = !overlay.rebuild;
  // Session M: a clip without the fit the switch asks for (an upload whose whole-rally fit still runs) draws the
  // checked flights, so the switch shows that rather than its disabled choice. Every demo clip has both fits.
  const flights = byId("flights-source");
  if ((flights.value === "v2" && !overlay.side_view_v2) || (flights.value === "rebuild" && !overlay.rebuild)) {
    flights.value = "checked";
  }
  byId("side-caption").textContent = sideCaption(overlay);
  byId("side-plain").textContent = SIDE_PLAIN[flightsMode()];
  byId("rejected-count").textContent = String(sidePaths().rejected.length);
}

// Session O: the side view's one-line caption, by the flights it draws (the full caption is under "More about this
// view").
const SIDE_PLAIN = {
  v2: "The ball's path seen from the side of the court (camera end on the left), from a fit of the whole rally: a " +
    "preview, not scored. Heights are estimates from one camera (about half a metre either way); flights that fail " +
    "a physics check are left out.",
  checked: "The ball's checked flights seen from the side of the court (camera end on the left). Heights are " +
    "estimates from one camera; flights that fail a physics check are left out.",
  rebuild: "The whole rally rebuilt from the side (camera end on the left): a preview, not scored; dashed where the " +
    "camera lost the ball and physics fills in.",
};

// ------------------------------------------------------------ event table

function describeEvent(row) {
  if (row.event === "contact") {
    const before = row.before_log ? "; before the rally log, not scored" : "";   // session L
    return `contact: ${row.surface}${row.side ? ` (${row.side})` : ""}${before}`;
  }
  if (row.event === "server_bounce") {      // session K2: from the serve's evidence, not a row of the rally log
    return `server's bounce (${row.side}; from the serve's evidence)`;
  }
  if (row.event === "found_serve") {        // session L: a serve the log does not have
    return "serve (session L's serve check; not in the rally log, not scored)";
  }
  return row.event.replace("_", " ");
}

function whereText(row) {
  const parts = [];
  if (row.who) {
    parts.push(row.who);
  }
  if (row.court_m) {
    parts.push(`(${row.court_m.map((v) => v.toFixed(1)).join(", ")}) m`);
  }
  return parts.join(" ");
}

// The calls cell: each call's text; for the serve, its block of details and the verdict instead (session K2: the
// same calls, as "p, called or no call against the threshold", or "not seen").
function callsCell(row) {
  const cell = document.createElement("td");
  const block = serveBlockOf(row);
  if (block) {
    for (const item of [...block.lines, block.verdict].filter(Boolean)) {
      const line = document.createElement("div");
      line.textContent = item.text;
      line.className = item.called ? "decided" : "abstained";
      cell.append(line);
    }
    return cell;
  }
  for (const call of row.calls) {
    const line = document.createElement("div");
    const source = call.point_source === "flight" ? " · landing point from the 3D flight" : "";
    line.textContent = `${call.kind}: ${call.text}${source}`;
    line.className = call.decision === "abstain" ? "abstained" : "decided";
    cell.append(line);
  }
  return cell;
}

function tableRow(row) {
  const tr = document.createElement("tr");
  tr.dataset.frame = String(row.frame);
  const cells = [(row.frame / state.clip.fps).toFixed(2), `${row.frame} (src ${row.source_frame})`,
                 describeEvent(row), whereText(row)];
  for (const text of cells) {
    const td = document.createElement("td");
    td.textContent = text;
    tr.append(td);
  }
  tr.append(callsCell(row));
  const why = document.createElement("td");
  why.className = "reason";
  why.textContent = row.calls.map((call) => call.reason).filter(Boolean).join("; ");
  tr.append(why);
  tr.addEventListener("click", () => seekToFrame(row.frame));
  return tr;
}

// The line under the event list: how many contacts the tags leave out, and that the scores count them all.
function tagsNote(events) {
  const counts = events.tag_counts;
  if (!counts || counts.mode !== "typed") {
    return "";
  }
  if (byId("show-all-tags").checked) {
    return "Every contact tagged, untyped ones included. The scores count every contact.";
  }
  return `${counts.untyped_hidden} untyped contacts hidden; ${counts.merged} merged into a burst's tag ` +
    "(same kind within 5 frames: the most probable shows). Tags show typed contacts only (floor, glass, mesh, " +
    "net, racket) and the calls; body contacts count as untyped (the log marks them \"other\"). The scores " +
    "count every contact. Tick \"all contacts\" to see them all.";
}

// Session L: the header line of the play before the rally log, as a full-width row above that play's rows.
function beforeLogRow(text) {
  const tr = document.createElement("tr");
  tr.className = "before-log";
  const td = document.createElement("td");
  td.colSpan = 6;
  td.textContent = text;
  tr.append(td);
  return tr;
}

function renderEventTable() {
  const body = byId("events").querySelector("tbody");
  const rows = state.events.rows.filter(tagShown).map(tableRow);
  const beforeLog = state.events.before_log;
  body.replaceChildren(...(beforeLog ? [beforeLogRow(beforeLog.text)] : []), ...rows);
  byId("tags-note").textContent = tagsNote(state.events);
  byId("events-status").hidden = state.events.status !== "pending";
  byId("event-json").textContent = JSON.stringify(state.events.rallies, null, 1);
}

// The newest event's rows (at most BADGE_FRAMES old) are "current"; older rows whose line is still in the panel are
// "recent", in a lighter shade. Session J: before, every row of the last 2.5 s had the one shade, so the top of the
// highlighted block, read first, was up to 2.5 s old.
function highlightRows(frame) {
  const rows = [...byId("events").querySelectorAll("tbody tr")];
  const inPanel = (tr) => Number(tr.dataset.frame) <= frame && frame < Number(tr.dataset.frame) + BADGE_FRAMES;
  const live = rows.filter(inPanel).map((tr) => Number(tr.dataset.frame));
  const newest = live.length ? Math.max(...live) : null;
  for (const tr of rows) {
    const isNewest = Number(tr.dataset.frame) === newest;
    tr.classList.toggle("current", isNewest);
    tr.classList.toggle("recent", !isNewest && inPanel(tr));
  }
}

// ---------------------------------------------------------------- scouting

// Session O: plain labels (the numbers and their formats are unchanged).
const METRIC_LABELS = {
  zone_share: "Time at the net / mid-court / back",
  partner_distance_m: "Distance to partner",
  distance_m_per_min: "Distance covered per minute",
  sprints_per_min: "Sprints per minute",
  accelerations_per_min: "Accelerations per minute",
  lateral_share: "Share of movement sideways",
  winners: "Winners",
  errors: "Errors",
  forced_vs_unforced: "Forced vs unforced errors",
  outcomes: "Winners and errors",
};
const TRUST_WORDS = { reliable: "Reliable", indicative: "Indicative", unreliable: "Unreliable" };
// Session I: the outcome counts in scouting.json are 0 because no rally outcome is ever called (the outcome call
// abstains on every rally), not because none happened; the page says "withheld" instead of showing a 0.
const OUTCOMES_WITHHELD = {
  value: "withheld",
  trust: "unreliable",
  // Session O: the same facts in plain words (before: "the outcome call abstains on every rally (0 of 12 called on
  // eval)").
  reason: "they need who won each rally, and the referee calls no rally's winner (0 of 12 called on the held-out " +
    "rallies); forced against unforced is a judgement call, not computed",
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

function element(tag, className, text) {
  const el = document.createElement(tag);
  el.className = className;
  if (text !== undefined) {
    el.textContent = text;
  }
  return el;
}

// The flag a card carries: the trust and reason most of its metrics share.
function commonTrust(metrics) {
  const counts = new Map();
  for (const metric of metrics) {
    const key = `${metric.trust}\n${metric.reason}`;
    counts.set(key, (counts.get(key) || 0) + 1);
  }
  const [trust, reason] = [...counts.entries()].sort((a, b) => b[1] - a[1])[0][0].split("\n");
  return { trust, reason };
}

function flagPill(trust, words) {
  return element("span", `trust ${trust}`, words || TRUST_WORDS[trust] || trust);
}

function heatmapCanvas(heatmap) {
  // Rows run from y = 0 (near end) upwards; draw the near end at the bottom.
  const rows = heatmap.value.length;
  const cols = heatmap.value[0].length;
  const canvas = document.createElement("canvas");
  canvas.width = cols * HEATMAP_PX_PER_CELL;
  canvas.height = rows * HEATMAP_PX_PER_CELL;
  canvas.className = "heatmap";
  canvas.title = `Heatmap (${heatmap.trust}): ${heatmap.reason}`;
  const ctx = canvas.getContext("2d");
  const peak = Math.max(...heatmap.value.flat(), 1e-9);
  heatmap.value.forEach((row, r) => row.forEach((seconds, c) => {
    ctx.fillStyle = `rgba(214, 40, 40, ${seconds / peak})`;
    ctx.fillRect(c * HEATMAP_PX_PER_CELL, (rows - 1 - r) * HEATMAP_PX_PER_CELL, HEATMAP_PX_PER_CELL, HEATMAP_PX_PER_CELL);
  }));
  return canvas;
}

// Session O: one card per player, named by where they play in this rally: the metrics as tiles, the trust flag and
// its why once (with any reason a metric adds), and the winners and errors "Withheld", with why (session I).
function playerCard(name, panel) {
  const card = element("article", "card scout");
  const head = element("div", "scout-head");
  const dot = element("span", "team-dot");
  dot.style.background = playerColour({ name });
  const metrics = ["positioning", "movement"].flatMap((group) => Object.entries(panel[group]))
    .filter(([metric]) => metric !== "heatmap_seconds");
  const flag = commonTrust(metrics.map(([, value]) => value));
  head.append(dot, element("h3", "", personName(name)), flagPill(flag.trust));
  const tiles = element("div", "metrics");
  tiles.append(...metrics.map(([metric, value]) => metricTile(metric, value)));
  const where = element("div", "metric heat");
  where.append(element("span", "metric-label", "Where they stood"), heatmapCanvas(panel.positioning.heatmap_seconds));
  tiles.append(where);
  const why = element("div", "scout-why");
  why.append(element("p", "", `${TRUST_WORDS[flag.trust] || flag.trust}: ${flag.reason}.`),
             ...extraReasons(metrics, flag).map((text) => element("p", "", text)));
  const withheld = element("div", "withheld");
  withheld.append(element("span", "metric-label", METRIC_LABELS.outcomes), flagPill("unreliable", "Withheld"),
                  element("p", "scout-why", `Why: ${OUTCOMES_WITHHELD.reason}.`));
  card.append(head, element("p", "scout-sub", `${panel.tracked_seconds.toFixed(0)} s tracked across the video`),
              tiles, why, withheld);
  return card;
}

function metricTile(name, metric) {
  const tile = element("div", name === "zone_share" ? "metric wide" : "metric");
  tile.append(element("span", "metric-label", METRIC_LABELS[name] || name),
              element("span", "metric-value", formatValue(name, metric.value)));
  return tile;
}

// What a metric's reason adds to the card's (its other clauses), or its own flag where that differs.
function extraReasons(metrics, flag) {
  const shared = flag.reason.split("; ");
  return metrics.filter(([, value]) => value.reason !== flag.reason || value.trust !== flag.trust)
    .map(([metric, value]) => {
      const extra = value.reason.split("; ").filter((clause) => !shared.includes(clause)).join("; ");
      const trust = value.trust !== flag.trust ? `${TRUST_WORDS[value.trust] || value.trust}: ` : "also ";
      return `${METRIC_LABELS[metric] || metric}: ${trust}${extra || value.reason}.`;
    });
}

function sidesCard(sides) {
  const card = element("article", "card scout sides");
  const head = element("div", "scout-head");
  const value = sides.value;
  const called = value.points ? { ...sides, value: `near ${value.near} / far ${value.far} of ${value.points}` }
    : OUTCOMES_WITHHELD;
  head.append(element("h3", "", "Points won by court end"),
              called === OUTCOMES_WITHHELD ? flagPill("unreliable", "Withheld") : flagPill(called.trust));
  card.append(head, element("p", "metric-value big", called === OUTCOMES_WITHHELD ? "Withheld" : called.value),
              element("p", "scout-why", `Why: ${called.reason}`));
  return card;
}

function renderScouting() {
  const container = byId("scouting");
  container.replaceChildren();
  if (state.scouting.status === "pending") {
    byId("scouting-scope").textContent = "Scouting pending: the pipeline has not written its scouting file yet.";
    return;
  }
  byId("scouting-scope").textContent = "Measured across every live rally in the video, not only this one " +
    "(highlights show a selection of points, not the whole match). Each player is named by where they play in this " +
    "rally; every number carries a flag for how far it can be trusted.";
  for (const [name, panel] of Object.entries(state.scouting.players)) {
    container.append(playerCard(name, panel));
  }
  if (state.scouting.sides) {
    container.append(sidesCard(state.scouting.sides));
  }
}

// ------------------------------------------------------------------- start

function ballNote(overlay) {
  if (overlay.ball_source === "raw_detections") {
    return `Ball: raw detections (WASB rank-1 peaks with score ≥ ${overlay.ball_min_score}); no track for this shot.`;
  }
  if (overlay.ball_source === null) {
    return "Ball: no ball data for this shot.";
  }
  const flights = (overlay.flights || []).length;
  if (rawBall() || !overlay.ball_clean) {
    return `Ball: raw detections, every per-frame track point (hollow points are filled in, not detected)` +
      `${flights ? `; ${flights} fitted 3D flights dashed green` : ""}.`;
  }
  const counts = overlay.ball_clean.counts;
  if (counts.mode === "track") {
    return `Ball: shown wherever its track is consistent, ${counts.shown} of ${counts.pieces} runs in this clip ` +
      "(a run needs 4 detections in a row, each where the last two predict it; jumps that come straight back, " +
      "things that do not move and runs on a player's head or feet are hidden; the ring shows only on a frame " +
      "with a detection, so it blinks off for a gap of 1 to 3 frames while the trail carries on through it). " +
      "The trail is the run's detections, smoothed, restarting at contacts and sharp turns. " +
      "Hidden detections stay in the scored track: the scores are unchanged. Tick \"raw detections\" to see " +
      "every detection.";
  }
  return `Ball: confirmed path segments only, ${counts.shown} of ${counts.pieces} track pieces in this clip ` +
    "(each piece needs 8 detected frames, 60% of its frames detected, its fitted curve within 5 px, up to 10 px " +
    "for a fast ball, real movement, and no start on a player's head or feet; a piece is also cut where its " +
    `path bends, ${counts.bend_cuts || 0} such cuts here). The hidden pieces stay in the scored track: the ` +
    "scores are unchanged. Tick \"raw detections\" to see every detection.";
}

async function loadClip(clip) {
  const base = `${clip.base || ""}data/${clip.id}/`;     // session Q: a sample match's clips sit in its folder
  const [overlay, events, scouting] = await Promise.all(
    ["overlay.json", "events.json", "scouting.json"].map((name) => loadJson(base + name)));
  state.clip = clip;
  state.overlay = overlay;
  state.index = buildIndex(overlay);
  state.events = withPointAtItsContact(events, clip);    // session S: the point at its deciding contact's time
  state.scouting = scouting;
  state.people = playerPlaces(overlay);
  state.frame = null;
  state.listFrame = null;
  state.feed.follow = true;       // session Q: a new clip's feed follows its video
  byId("feed-now").hidden = true;
  byId("synthetic-banner").hidden = !clip.synthetic;
  const [tag, why] = clipTag(clip);            // session Q: a short kicker, its explanation in an ⓘ
  byId("clip-label").textContent = tag;
  byId("clip-label-tip").textContent = why;
  byId("clip-label-info").hidden = !why;
  byId("clip-title").textContent = clipTitle(clip);
  const canvas = byId("overlay");
  canvas.width = clip.width;      // draw in source pixels; CSS scales the canvas with the video
  canvas.height = clip.height;
  byId("scrub").max = String(clip.n_frames - 1);
  byId("ball-note").textContent = ballNote(overlay);
  updateSideTexts();
  // Session I's 3D view needs the clip's view3d block; data built before it (older app runs) has none.
  byId("view3d-toggle").hidden = !overlay.view3d;
  byId("view3d-panel").hidden = byId("view3d-panel").hidden || !overlay.view3d;
  if (!overlay.view3d) {
    byId("side-panel").hidden = false;   // session O: the side view's tab, when the 3D tab cannot show
  }
  byId("video").src = `${clip.base || ""}${clip.video}`;
  byId("video").playbackRate = Number(byId("speed").value);
  renderEventTable();
  renderEventList();
  renderSummary();
  renderLegend();
  renderAdvanced(base);
  renderScouting();
  markCurrentCard();
  showFrame(0);
}

function togglePlay() {
  const video = byId("video");
  if (video.paused) {
    video.play();
  } else {
    video.pause();
  }
}

// Session O: the keys. Space plays and pauses (as before, except in a form field: a checkbox keeps its own space);
// the left and right arrows step one frame.
function onKey(event) {
  const field = ["INPUT", "SELECT", "TEXTAREA"].includes(event.target.tagName);
  if (event.key === " " && !field) {
    event.preventDefault();
    togglePlay();
  } else if ((event.key === "ArrowLeft" || event.key === "ArrowRight") && !field && state.clip &&
             !byId("viewer").hidden) {
    event.preventDefault();
    seekToFrame(state.frame + (event.key === "ArrowLeft" ? -1 : 1));
  }
}

function wireControls() {
  const picker = byId("clip-picker");        // its options: setClips
  picker.addEventListener("change", () => showClip(Number(picker.value)).catch(showLoadError));
  for (const id of ["show-court", "show-walls", "show-ball", "show-players", "show-badges", "show-uncertainty",
                    "show-rejected"]) {
    byId(id).addEventListener("change", redraw);
  }
  byId("show-badges").checked = EVENT_PANEL_DEFAULT;
  byId("flights-source").value = FLIGHTS_DEFAULT;
  byId("ball-path").value = BALL_PATH_DEFAULT;
  byId("ball-path").addEventListener("change", redraw);
  byId("flights-source").addEventListener("change", () => {
    updateSideTexts();
    redraw();
  });
  byId("show-raw").addEventListener("change", () => {
    byId("ball-note").textContent = ballNote(state.overlay);
    redraw();
  });
  byId("show-all-tags").addEventListener("change", () => {
    renderEventTable();
    renderEventList();
    redraw();
  });
  byId("play").addEventListener("click", togglePlay);
  byId("speed").addEventListener("change", () => { byId("video").playbackRate = Number(byId("speed").value); });
  byId("step-back").addEventListener("click", () => seekToFrame(state.frame - 1));
  byId("step-forward").addEventListener("click", () => seekToFrame(state.frame + 1));
  byId("scrub").addEventListener("input", () => seekToFrame(Number(byId("scrub").value)));
  wireView3d();                   // demo/view3d.js (session I)
  wireFeed();                     // session Q
  byId("tab-side").addEventListener("click", () => showViewTab("side"));
  byId("view3d-toggle").addEventListener("click", () => showViewTab("3d"));
  document.addEventListener("keydown", onKey);
}

// Session O: the side view and the 3D view are two tabs; the 3D view draws only while its tab is open (view3d.js).
function showViewTab(name) {
  byId("side-panel").hidden = name !== "side";
  byId("view3d-panel").hidden = name !== "3d";
  byId("tab-side").setAttribute("aria-selected", String(name === "side"));
  byId("view3d-toggle").setAttribute("aria-selected", String(name === "3d"));
  drawView3d(state.frame);
}

// Session M: one line on the first screen linking to the live web app, only once LIVE_APP_URL is set.
// Session O: the line sits in the header, and the front's "Try your own clip" button shows with it.
function showLiveAppLink() {
  if (!LIVE_APP_URL) {
    return;
  }
  const link = document.createElement("a");
  link.href = LIVE_APP_URL;
  link.textContent = "Try it on your own clip";
  byId("live-app").append(link);
  byId("live-app").hidden = false;
  byId("try-own").href = LIVE_APP_URL;
  byId("try-own").hidden = false;
}

// Session O: the footer's method and deck links, each only once its link is set.
function showFooterLinks() {
  for (const [id, url] of [["method-link", METHOD_URL], ["deck-link", DECK_URL]]) {
    byId(id).hidden = !url;
    if (url) {
      byId(id).href = url;
    }
  }
}

// ------------------------------------------------------------ front and clips (session O)

// The web app serves this page under /samples/<clip>/ and /run/<id>/, where it opens on a clip.
function inApp() {
  return /\/(samples|run|runs)\//.test(location.pathname);
}

// Session Q: an app run's own page (/run/<id>/), which opens on its match.
function inRun() {
  return /\/(run|runs)\//.test(location.pathname);
}

// A value in the address's fragment ("#clip=<id>", "#match=<id>", "#match=<id>&clip=<id>"); null when absent.
function hashValue(name) {
  const found = new RegExp(`(?:^#|&)${name}=([^&]*)`).exec(location.hash);
  return found ? decodeURIComponent(found[1]) : null;
}

function clipFromHash() {
  return hashValue("clip");
}

// The front shows only on the demo site with no clip or match asked for.
function wantsFront() {
  return !inApp() && clipFromHash() === null && hashValue("match") === null;
}

// Session Q: the clips the viewer can open (the demo's, an app run's, or a sample match's); Advanced's picker and "More
// rallies" list them.
function setClips(clips) {
  state.clips = clips;
  byId("clip-picker").replaceChildren(...clips.map((clip, i) => {
    const option = document.createElement("option");
    option.value = String(i);
    option.textContent = clip.title;
    return option;
  }));
  byId("clip-strip").replaceChildren(...clips.map(clipCard));
  byId("more-rallies").hidden = clips.length < 2;     // an app run of one rally has nothing to switch to
}

// Session Q: the sample matches the site has (matches/index.json, from scripts/export_site.py); none without it.
async function sampleMatchList() {
  const response = await fetch(MATCHES_INDEX);
  return response.ok ? (await response.json()).matches : [];
}

// Session Q: a sample match: an app run's precomputed page data in matches/<id>/, its clips read from there.
async function sampleMatch(entry) {
  const base = `matches/${entry.id}/`;
  const { clips } = await loadJson(`${base}data/clips.json`);
  const withBase = clips.map((clip) => ({ ...clip, base }));
  const rallies = await loadRunRallies(base, withBase);
  return { id: entry.id, sample: true, title: entry.title, facts: runFacts(entry.seconds, rallies), rallies,
           clips: withBase };
}

// Session Q: an app run's match: its video's name and length from the app (/api/status/<id>, the id on the run's
// banner), its rallies from its own clips.
async function runMatch() {
  const line = document.getElementById("fit-status");
  const status = line && line.dataset.id ? await loadJson(`/api/status/${line.dataset.id}`) : {};
  const rallies = await loadRunRallies("", state.clips);
  return { id: "run", sample: false, title: status.source || "Your video", rallies, clips: state.clips,
           facts: runFacts(status.facts ? status.facts.duration_s : null, rallies) };
}

async function route() {
  if (wantsFront()) {
    showFront();
    return;
  }
  const matchId = hashValue("match");
  if (matchId && (!state.match || state.match.id !== matchId)) {
    const entry = (await sampleMatchList()).find((match) => match.id === matchId);
    if (!entry) {
      throw new Error(`no sample match "${matchId}"`);
    }
    state.match = await sampleMatch(entry);
    setClips(state.match.clips);
  } else if (!matchId && state.match && state.match.sample) {
    leaveSampleMatch();
  }
  const index = Math.max(0, state.clips.findIndex((clip) => clip.id === clipFromHash()));
  if (!state.clip || state.clip !== state.clips[index] || byId("viewer").hidden) {
    await showClip(index);
  }
}

// Back from a sample match to the demo's own clips.
function leaveSampleMatch() {
  state.match = null;
  setClips(state.demoClips);
}

function showFront() {
  byId("video").pause();
  if (state.match && state.match.sample) {
    leaveSampleMatch();
  }
  byId("viewer").hidden = true;
  byId("front").hidden = false;
  document.title = "Padel AI Referee";
  renderFrontMatches().catch(showLoadError);
}

// Session Q: the front's matches, above the rally cards: the sample matches first, then the demo's own clips as their
// matches (Rotterdam's 6, Kuwait's 2). Built once; a block opens its rally.
async function renderFrontMatches() {
  if (state.frontMatches) {
    return;
  }
  state.frontMatches = true;
  const blocks = [];
  for (const entry of await sampleMatchList()) {
    const match = await sampleMatch(entry);
    blocks.push(matchBlock(match, (rally) => {
      location.hash = `#match=${encodeURIComponent(match.id)}&clip=${encodeURIComponent(rally.clip.id)}`;
      scrollTo(0, 0);
    }));
  }
  for (const group of demoMatches(state.demoClips)) {
    const rallies = await loadMatchRallies(group.clips);
    blocks.push(matchBlock({ title: group.title, facts: clipsFacts(group.clips, rallies), rallies },
                           (rally) => openClip(state.demoClips.indexOf(rally.clip))));
  }
  byId("front-matches").replaceChildren(...blocks);
}

async function showClip(index) {
  byId("front").hidden = true;
  byId("viewer").hidden = false;
  byId("clip-picker").value = String(index);
  await loadClip(state.clips[index]);
  renderMatchView();
  document.title = `${clipTitle(state.clip)} · Padel AI Referee`;
  if (!state.loopStarted) {
    startFrameLoop();
    state.loopStarted = true;
  }
}

// A card's or a strip block's click: the address keeps the clip (#clip=<id>; #match=<id>&clip=<id> in a sample
// match), so a reload or a shared link opens it. From a match's strip the page goes to the rally, else to the top.
function openClip(index, toRally = false) {
  const match = state.match && state.match.sample ? `match=${encodeURIComponent(state.match.id)}&` : "";
  const hash = `#${match}clip=${encodeURIComponent(state.clips[index].id)}`;
  if (location.hash === hash) {
    showClip(index).catch(showLoadError);
  } else {
    location.hash = hash;
  }
  if (toRally) {
    byId("clip-head").scrollIntoView();
  } else {
    scrollTo(0, 0);
  }
}

function clipSeconds(clip) {
  return clip.n_frames / clip.fps;
}

// Where a clip comes from, in plain words: the split decides it for Rotterdam, the label for Kuwait; anything else
// is an upload to the web app.
function clipPlace(clip) {
  if (clip.synthetic) {
    return "Synthetic test";
  }
  if (clip.split === "eval" || clip.split === "dev") {
    return "Rotterdam 2026, women's final";
  }
  return /Kuwait/.test(clip.split_label || "") ? "Kuwait 2026, Coello/Tapia vs Tello/Arce" : "Your clip";
}

// Session Q: one short line: "Rotterdam 2026 · 0:37" (the place as on its card, the clip's length), or in a match
// "Rally 3 of 9" (its length is on its strip block and its card).
function clipTitle(clip) {
  const k = state.match ? state.match.rallies.findIndex((rally) => rally.clip && rally.clip.id === clip.id) : -1;
  return k >= 0 ? `Rally ${k + 1} of ${state.match.rallies.length}` :
    `${clipPlace(clip).split(",")[0]} · ${clock(clipSeconds(clip))}`;
}

// The line above the title: how far the clip was from the tuning (the split), in plain words.
// Session Q: [the short tag, its explanation for the ⓘ].
function clipTag(clip) {
  if (clip.split === "eval") {
    return ["Held-out rally", "Never used to tune the referee."];
  }
  if (clip.split === "dev") {
    return ["Tuning rally", "Used to tune the referee's settings."];
  }
  return /Kuwait/.test(clip.split_label || "") ? ["Another match", "Never used to tune the referee."]
    : ["Not labelled", "Nobody labelled this clip, so nothing here is scored."];
}

function shortTag(clip) {
  return { eval: "Held out", dev: "Tuning set" }[clip.split] || (/Kuwait/.test(clip.split_label || "") ?
    "Another match" : "Your clip");
}

function posterOf(clip) {
  return `${clip.base || ""}${clip.video.replace(/\.mp4$/, POSTER_SUFFIX)}`;
}

// An app run (/run/<id>/) has no stills: its cards show the court pattern, and no request is made for one.
function posterImage(clip) {
  if (inRun()) {
    return element("span", "no-poster");
  }
  const img = document.createElement("img");
  img.alt = "";
  img.src = posterOf(clip);
  img.addEventListener("error", () => { img.hidden = true; });   // no still: the court pattern shows
  return img;
}

function clipCard(clip, index) {
  const card = element("button", "clip-card");
  card.type = "button";
  card.dataset.clip = clip.id;
  const poster = element("span", "poster");
  poster.append(posterImage(clip), element("span", "poster-length", clock(clipSeconds(clip))));
  card.append(poster, element("span", "clip-card-title", clipPlace(clip).split(",")[0]),
              element("span", "clip-card-sub", shortTag(clip)));
  card.addEventListener("click", () => openClip(index));
  return card;
}

// The front's rally cards and its picture: the demo's own clips (the viewer's "More rallies" is setClips's).
function renderClipCards() {
  byId("clip-cards").replaceChildren(...state.demoClips.map(clipCard));
  if (state.demoClips.length) {
    byId("hero-picture").replaceChildren(posterImage(state.demoClips[0]));
  }
}

function markCurrentCard() {
  for (const card of byId("clip-strip").children) {
    card.classList.toggle("current", card.dataset.clip === state.clip.id);
  }
}

// The header's links: on the demo site they lead to the front; in the web app, to its home page.
function wireNavigation() {
  const toFront = () => {
    if (inApp()) {
      location.href = "/";
    } else {
      location.hash = "";
    }
  };
  if (inApp()) {
    byId("brand").href = "/";
    byId("nav-clips").textContent = "Home";
  }
  byId("back-to-clips").hidden = inApp();
  byId("back-to-clips").addEventListener("click", toFront);
  byId("nav-clips").addEventListener("click", () => {
    toFront();
    byId("clips-heading").scrollIntoView();
  });
  byId("watch-sample").addEventListener("click", () => openClip(0));
  addEventListener("hashchange", () => route().catch(showLoadError));
}

// ------------------------------------------------------------ plain words (session O)

function clock(seconds) {
  const whole = Math.max(0, Math.floor(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

function capital(text) {
  return text ? text[0].toUpperCase() + text.slice(1) : text;
}

// Each player's place in this rally: the slot (near_left, far_right, ...) the overlay gives them on most frames.
function playerPlaces(overlay) {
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
  const places = new Map();
  for (const [name, slots] of counts) {
    places.set(name, [...slots.entries()].sort((a, b) => b[1] - a[1])[0][0]);
  }
  return places;
}

// "Far team, left" for the slot far_left (left and right as the broadcast camera sees the court).
function slotName(slot) {
  const [side, hand] = (slot || "").split("_");
  return SIDE_WORDS[side] ? `${SIDE_WORDS[side]} team, ${hand}` : "A player";
}

function personName(name) {
  return state.people.has(name) ? slotName(state.people.get(name)) : "A player";
}

// "near" or "far": where team A (letter "A") or B plays in this rally; null if the overlay does not say.
function teamSide(letter) {
  for (const [name, slot] of state.people) {
    if (name.startsWith(`team_${letter}`)) {
      return slot.split("_")[0];
    }
  }
  return null;
}

// The colour of the team that plays on a side in this rally (the overlay's team colours).
function sideColour(side) {
  for (const [name, slot] of state.people) {
    if (slot.startsWith(side)) {
      return playerColour({ name });
    }
  }
  return null;
}

function confidenceText(call) {
  return call.confidence.toFixed(2);
}

// A call in the referee's words, said short (session Q): "In · 0.94" when called (0.90 or above); "Can't tell" with no
// leaning. Session T: a leaning is "Likely in", with no number beside it: a number there read as how sure the answer
// is, which it is not (it is the chance that the event is real and has that answer). The number is in the feed
// message's tooltip (leaningNumbers) and in the cards' ⓘ; Advanced keeps the raw text. The page says once, beside the
// feed, "Called only at 0.90 or above" (CALLED_RULE).
const CALLED_RULE = "Called only at 0.90 or above";

function callPhrase(call) {
  if (call.decision !== "abstain") {
    return `${DECISION_WORDS[call.decision] || capital(call.decision)} · ${confidenceText(call)}`;
  }
  return call.leaning ? `Likely ${LEAN_WORDS[call.leaning] || call.leaning}` : "Can't tell";
}

// Session T: a row's leanings with their numbers in plain words, for its feed message's tooltip: "In or out: likely
// in; 0.57 is the chance that it happened and is in". The point's: the chance that every contact it rests on is real.
function leaningNumbers(row) {
  return row.calls.filter((call) => call.decision === "abstain" && call.leaning).map((call) => {
    if (call.kind === "rally_outcome") {
      return `Likely: ${confidenceText(call)} is the chance that every contact the point rests on is real`;
    }
    const word = LEAN_WORDS[call.leaning] || call.leaning;
    return `${CHECK_WORDS[call.kind] || "In or out"}: likely ${word}; ${confidenceText(call)} is the chance that ` +
      `it happened and is ${word}`;
  }).join(". ");
}

function callNote(call) {
  if (call.decision !== "abstain") {
    return `called (${confidenceText(call)})`;
  }
  if (call.leaning) {
    return `not called (${confidenceText(call)})`;
  }
  return call.text.startsWith("no call: ") ? call.text.slice("no call: ".length) : `no leaning (${confidenceText(call)})`;
}

// What a row's calls say: for the serve, its verdict (its checks are in its lines); for any other row, each call, named
// by its check unless it is the row's own (a bounce's in or out, a point's winner, session P: a serve's verdict).
function rowCallText(row) {
  if (row.event === "outcome") {
    return pointWords(row)[1];          // session S: the call or the leaning, and the rule in a few words
  }
  const calls = row.event === "serve" ? row.calls.filter((call) => call.kind === "serve") : row.calls;
  const own = (call) => call.kind === "in_out" || (call.kind === "rally_outcome" && row.event === "outcome") ||
    (call.kind === "serve" && row.event === "serve");
  const named = (call) => `${CHECK_WORDS[call.kind] || call.kind}: ${callPhrase(call)}`;
  return calls.map((call) => (own(call) ? callPhrase(call) : named(call))).join(" · ");
}

// How sure the pipeline is that a contact happened, for a row with no call: "Likely (0.64)".
function sureText(row) {
  if (row.event_p === null || row.event_p === undefined || !["contact", "server_bounce"].includes(row.event)) {
    return "";
  }
  const word = row.event_p >= SURE_P ? "Sure" : row.event_p >= LIKELY_P ? "Likely" : "Unsure";
  return `${word} it happened (${row.event_p.toFixed(2)})`;
}

function eventWhat(row) {
  if (row.event === "contact") {
    return SURFACE_WHAT[row.surface] || "Contact";
  }
  if (row.event === "server_bounce" && (row.badge || "").startsWith("Bounce (came over the net")) {
    return "Bounce, came over the net";
  }
  return EVENT_WHAT[row.event] || capital(row.event.replace(/_/g, " "));
}

// Where on the court a point is: a wall by its face, else the side of the net and the third across.
function placeWords(row) {
  const [x, y] = row.court_m;
  if (row.surface === "glass" || row.surface === "mesh") {
    const wall = y >= 19.9 ? "far back wall" : y <= 0.1 ? "near back wall" : x <= 0.1 ? "left side wall" :
      x >= 9.9 ? "right side wall" : null;
    if (wall) {
      return capital(wall);
    }
  }
  const across = x < COURT.width / 3 ? "left" : x > 2 * COURT.width / 3 ? "right" : "middle";
  return `${y < COURT.net ? "Near" : "Far"} side, ${across}`;
}

function eventWhere(row) {
  if (row.event === "outcome") {
    const team = pointWords(row)[0];    // session S: the team the point goes to, or "Can't tell"
    return team === "Can't tell" ? team : `${team} won`;   // session T: who won, first
  }
  if (row.who) {
    return personName(row.who);
  }
  if (row.slot) {
    return slotName(row.slot);
  }
  if (row.court_m) {
    return placeWords(row);
  }
  return row.side ? `${SIDE_WORDS[row.side]} side` : "";
}

function notInLog(row) {
  return Boolean(row.before_log) || row.event === "found_serve" || row.event === "server_bounce";
}

// Session P: the words drawn on the video, the event list's own. A row's line: what happened, who or where, and its
// call ("Bounce · Near side, left · Likely in", session T's words), and "not in the rally log" for a row the log
// leaves out. The list's "Likely it happened (p)" is left off the video to keep its lines short (the data's badges
// never had it).
function panelText(row) {
  const parts = [eventWhat(row), eventWhere(row), row.calls.length ? rowCallText(row) : ""];
  return [...parts, notInLog(row) ? "not in the rally log" : ""].filter(Boolean).join(" · ");
}

// A serve block's lines on the video, as the list shows them: plain words, without the server's line (the serve's own
// line names the server).
function servePanelLines(block) {
  return block.lines.filter((line) => !line.text.startsWith("Server: ")).map((line) => plainServeLine(line.text));
}

// Seconds in the data's lines ("picks it up at 14.41 s") as the video's clock ("0:14").
function plainTimes(text) {
  return text.replace(/(\d+(?:\.\d+)?) s\b/g, (_, seconds) => clock(Number(seconds)));
}

// A player's box label: where they play in this rally ("Far team, right"), as the event list names them.
function playerLabel(player) {
  return player.name && state.people.has(player.name) ? personName(player.name) : slotName(player.slot);
}

// A serve line in plain words. The lines are the data's own (padel.viz.serve_block and before_log); a line that
// matches none of these forms is shown as it is. The data's lines are also in Advanced's full event log.
function plainServeLine(text) {
  const check = (rest) => {
    const called = rest.match(/^p ([\d.]+), called (\w+) \(([\d.]+) >= [\d.]+\)$/);
    if (called) {
      return `${capital(called[2].toLowerCase())} · ${called[3]}`;
    }
    const open = rest.match(/^p ([\d.]+), no call \(([\d.]+) < [\d.]+\)$/);
    if (open) {
      const p = Number(open[1]);
      return p === 0.5 ? "can't tell" : `likely ${p > 0.5 ? "yes" : "no"}`;     // session T: its number in the tooltip
    }
    return rest === "not seen" ? "can't tell (not seen)" : rest;
  };
  let match = text.match(/^Server: (\S+), (near|far) side$/);
  if (match) {
    return `Server: ${state.people.has(match[1]) ? personName(match[1]) : `${SIDE_WORDS[match[2]]} side`}`;
  }
  match = text.match(/^Server's bounce at ([\d.]+) s \(frame \d+\), behind the line: (.*)$/);
  if (match) {
    return `Server's bounce behind the line (at ${clock(Number(match[1]))}): ${check(match[2])}`;
  }
  match = text.match(/^(Server's bounce|Server behind the line|Hit below the waist|Lands in the box): (p .*|not seen)$/);
  if (match) {
    return `${match[1]}: ${check(match[2])}`;
  }
  // Session Q: the long forms said short (the data's whole line is the feed line's tooltip and in Advanced's log).
  match = text.match(/^Lands in the box: its first bounce, at ([\d.]+) s, is in the (.*) service box \(.*not a call\)$/);
  if (match) {
    return `First bounce in the ${match[2]} box at ${clock(Number(match[1]))} (not a call)`;
  }
  match = text.match(/^Server's own bounce: (seen) \(dropped about ([\d.]+ m) beside their feet, .*\)$/);
  if (match) {
    return `Server's own bounce: seen, ${match[2]} from their feet`;
  }
  if (/^Server's own bounce: not seen: the ball came over the net just before this hit/.test(text)) {
    return "Server's own bounce: not seen; looks like a return";
  }
  if (text === "Server's own bounce: not tracked (before the clip's first frame)") {
    return "Server's own bounce: before the clip starts";
  }
  match = text.match(/^Verdict \(calls version [\d.]+\): (.*)$/);
  if (match) {
    return `Verdict: ${plainBadgeCall(match[1])}`;
  }
  return text;
}

// A call as the badges write it (padel.viz.events_data.badge_call_text), in the referee's words.
function plainBadgeCall(text) {
  let match = text.match(/^no call \((.*)\)$/);
  if (match) {
    return `can't tell (${match[1]})`;
  }
  match = text.match(/^abstained ([\d.]+), leans (.+)$/);
  if (match) {
    return `likely ${LEAN_WORDS[match[2].toLowerCase()] || match[2].toLowerCase()}`;   // session T: as callPhrase
  }
  match = text.match(/^abstained ([\d.]+)$/);
  if (match) {
    return "can't tell";
  }
  match = text.match(/^([A-Z ]+) ([\d.]+)$/);
  return match ? `${DECISION_WORDS[match[1].toLowerCase()] || capital(match[1].toLowerCase())} · ${match[2]}` : text;
}

// The rows of the event list and the timeline: those the tags show (every row with "all contacts").
function listedRows() {
  return state.events.rows.filter(tagShown);
}

// ------------------------------------------------------------ the live feed (session Q)
// "What happened" works like a stream's live chat: each event appears when the video reaches it, newest at the bottom,
// and the feed follows the video. A seek rebuilds it up to that moment; scrolling up stops the following and shows
// "Jump to now"; clicking a message seeks the video there; "Show all" lists the whole rally at once. Each message is
// one short line: the time, an icon for the event's type, the team's colour and the plain words.

const SVG_NS = "http://www.w3.org/2000/svg";
const FEED_FOLLOW_SLACK_PX = 24;      // the feed counts as "at the newest" within this many pixels of its end
// Each event type's icon: a glyph drawn in ink on a square of the type's colour (KIND_COLOURS), 16 x 16 px.
const KIND_GLYPHS = {
  bounce: [["polyline", { points: "4,4 8,12 12,4" }]],                                    // the ball's V
  hit: [["circle", { cx: 7, cy: 7, r: 3.5 }], ["line", { x1: 9.5, y1: 9.5, x2: 13, y2: 13 }]],   // a racket
  wall: [["line", { x1: 8, y1: 3, x2: 8, y2: 13 }]],                                     // a wall
  serve: [["polyline", { points: "4,12 12,4" }], ["polyline", { points: "7,4 12,4 12,9" }]],     // the ball going up
  point: [["polygon", { points: "5,13 5,3 12,6 5,9" }]],                                 // a flag
  other: [["circle", { cx: 8, cy: 8, r: 2 }]],
};

function svgElement(tag, attributes = {}) {
  const el = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attributes)) {
    el.setAttribute(name, String(value));
  }
  return el;
}

function kindIcon(kind) {
  const svg = svgElement("svg", { class: "ev-icon", viewBox: "0 0 16 16", width: 16, height: 16, "aria-hidden": "true" });
  svg.append(svgElement("rect", { width: 16, height: 16, rx: 4, fill: KIND_COLOURS[kind] || KIND_COLOURS.other }),
             ...(KIND_GLYPHS[kind] || KIND_GLYPHS.other).map(([tag, attributes]) => svgElement(tag, attributes)));
  return svg;
}

// The colour of the team a message is about: the player's (a hit, a serve), the server's side (a serve the log does not
// have), the side a point is called for or leans to; null for a bounce, a wall or the net.
function rowTeamColour(row) {
  if (row.who) {
    return playerColour({ name: row.who });
  }
  if (row.event === "found_serve" && row.slot) {
    return sideColour(row.slot.split("_")[0]);
  }
  const call = row.event === "outcome" ? row.calls.find((c) => c.kind === "rally_outcome") : null;
  const side = call ? (call.decision !== "abstain" ? call.decision : (call.leaning || "").split(" ")[0]) : null;
  return side === "near" || side === "far" ? sideColour(side) : null;
}

// One message: time, type icon, team dot, then "what · who or where · call" (session P's words, said short), a serve's
// lines under it, "Not in the rally log" as a small tag. How sure a contact with no call is lives in its tooltip.
function feedItem(row) {
  const item = element("li", `ev kind-${row.kind}`);
  item.dataset.frame = String(row.frame);
  item.dataset.event = row.event;
  item.dataset.surface = row.surface || "";
  const button = element("button", "ev-button");
  button.type = "button";
  button.title = [row.calls.length ? leaningNumbers(row) : sureText(row), notInLog(row) ? "Not scored" : ""]
    .filter(Boolean).join(" · ");
  const body = element("span", "ev-body");
  const parts = [["ev-what", eventWhat(row)], ["ev-where", eventWhere(row)],
                 ["ev-call", row.calls.length ? rowCallText(row) : ""]].filter(([, text]) => text);
  parts.forEach(([name, text], k) => body.append(...(k ? [element("span", "ev-sep", " · ")] : []),
                                                 element("span", name, text)));
  if (notInLog(row)) {
    body.append(element("span", "ev-tag", "Not in the rally log"));
  }
  const block = serveBlockOf(row);
  if (block) {
    const lines = element("span", "ev-lines");
    // The server is the item's own "who".
    lines.append(...block.lines.filter((line) => !line.text.startsWith("Server: "))
      .map((line) => {
        const said = element("span", "ev-line", plainServeLine(line.text));
        said.title = line.text;               // session Q: the data's whole line
        return said;
      }));
    body.append(lines);
  }
  const colour = rowTeamColour(row);
  const team = element("span", colour ? "team-dot ev-team" : "team-dot ev-team none");
  team.style.background = colour || "transparent";
  button.append(element("span", "ev-time", clock(row.frame / state.clip.fps)), kindIcon(row.kind), team, body);
  button.addEventListener("click", () => seekToFrame(row.frame));
  item.append(button);
  return item;
}

// The feed's first message, at 0:00: the play before the rally log (session L), or K2's line before the first tag.
function openingItem() {
  const beforeLog = state.events.before_log;
  const before = state.events.before_first_tag;
  const text = beforeLog ? `Until ${clock(beforeLog.until / state.clip.fps)}: play before the rally log, not scored`
    : before && before.until > 0 ? plainTimes(before.text) : null;
  return text ? { frame: 0, el: element("li", "ev-note", text) } : null;
}

// The feed's messages for this clip, in the list's order: { frame, el }.
function renderEventList() {
  const opening = openingItem();
  const rows = listedRows().map((row) => ({ frame: row.frame, el: feedItem(row) }));
  state.feed.items = opening ? [opening, ...rows] : rows;
  state.feed.count = -1;
  const counts = state.events.tag_counts;
  const repeats = counts && counts.merged ? ` and ${counts.merged} repeats` : "";
  byId("event-list-note").textContent = counts && counts.mode === "typed" && !byId("show-all-tags").checked ?
    `${counts.untyped_hidden} unclear contacts${repeats} are not listed; the scores count every contact. ` +
    "Advanced → \"All contacts\" lists them." : "";
  renderTimeline();
  updateFeed(state.frame === null ? 0 : state.frame);
}

function renderTimeline() {
  const last = Math.max(1, state.clip.n_frames - 1);
  byId("timeline-marks").replaceChildren(...listedRows().filter((row) => row.badge).map((row) => {
    const mark = element("button", `tl-mark kind-${row.kind}`);
    mark.type = "button";
    mark.style.left = `${(100 * row.frame) / last}%`;
    mark.title = `${clock(row.frame / state.clip.fps)} ${eventWhat(row)}`;   // also its name for a screen reader
    mark.addEventListener("click", () => seekToFrame(row.frame));
    return mark;
  }));
}

// The messages up to the frame (every one with "Show all"), rebuilt only when that set changes; then the highlight,
// the live stats line, and the scroll: to the newest message while the feed follows the video.
function updateFeed(frame) {
  const feed = state.feed;
  const shown = feed.all ? feed.items : feed.items.filter((item) => item.frame <= frame);
  if (shown.length !== feed.count) {
    const more = feed.count >= 0 && shown.length > feed.count;
    byId("event-list").replaceChildren(...shown.map((item) => item.el));
    feed.count = shown.length;
    if (more && !feed.follow) {
      byId("feed-now").hidden = false;     // new messages arrived below while the reader is scrolled up
    }
  }
  byId("feed-stats").textContent = statsLine(frame) || "";
  const current = highlightList(frame);
  if (feed.follow && (!feed.all || current)) {
    scrollFeed(feed.all ? current : null);
  }
}

// Scroll the feed to a message (a third from the top), or to its end; remember where, so a scroll event that moves it
// elsewhere is the reader's.
function scrollFeed(target) {
  const list = byId("event-list");
  list.scrollTop = target ? target.offsetTop - list.clientHeight / 3 : list.scrollHeight;
  state.feed.top = list.scrollTop;
}

// The reader scrolled: the feed stops following the video until it is back at its end (live) or "Jump to now".
function onFeedScroll() {
  const list = byId("event-list");
  if (Math.abs(list.scrollTop - state.feed.top) <= 2) {
    return;                                 // the feed's own scroll
  }
  const atEnd = list.scrollHeight - list.scrollTop - list.clientHeight <= FEED_FOLLOW_SLACK_PX;
  state.feed.follow = atEnd && !state.feed.all;
  state.feed.top = list.scrollTop;
  byId("feed-now").hidden = state.feed.follow;
}

function jumpToNow() {
  state.feed.follow = true;
  byId("feed-now").hidden = true;
  state.listFrame = null;                   // so "Show all" scrolls to the current message again
  updateFeed(state.frame === null ? 0 : state.frame);
}

function wireFeed() {
  byId("feed-all").checked = false;         // the feed opens live
  byId("feed-all").addEventListener("change", () => {
    state.feed.all = byId("feed-all").checked;
    state.feed.count = -1;
    jumpToNow();
  });
  byId("event-list").addEventListener("scroll", onFeedScroll);
  byId("feed-now").addEventListener("click", jumpToNow);
}

// The feed's current message (the newest whose line would be on the video's panel) and the older ones still there, as
// the full event log's rows (highlightRows); returns the current message's element when it changed, else null.
function highlightList(frame) {
  const messages = [...byId("event-list").children].filter((item) => item.dataset.frame !== undefined);
  const inPanel = (item) => Number(item.dataset.frame) <= frame && frame < Number(item.dataset.frame) + BADGE_FRAMES;
  const live = messages.filter(inPanel).map((item) => Number(item.dataset.frame));
  const newest = live.length ? Math.max(...live) : null;
  for (const item of messages) {
    const isNewest = Number(item.dataset.frame) === newest;
    item.classList.toggle("current", isNewest);
    item.classList.toggle("recent", !isNewest && inPanel(item));
  }
  const changed = newest !== state.listFrame;
  state.listFrame = newest;
  return changed && newest !== null ? messages.find((item) => Number(item.dataset.frame) === newest) : null;
}

// ------------------------------------------------------------ the match (session Q)
// A run's page, a sample match and the demo's front show a match's results on top: a scoreboard per team with three
// numbers kept apart and never added into one score (points called at 0.90 or above, points it only leans to, and
// "Can't tell"), a strip of the rallies in time order (width by length, colour by the point's call), and one totals
// row. Every value comes from each rally's own events.json: its rally_stats (length, hits, bounces) and its point's call,
// as the rally's own cards read them.

// padel.scouting.identity names the darker shirts team_A and the lighter team_B, the same in every rally of a video.
const TEAM_WORDS = { A: "Dark shirts", B: "Light shirts" };
const LEAN_TINT_ALPHA = 0.35;         // a rally the referee only leans on: its team's colour, light
const CANT_TELL_COLOUR = "#D9D4C7";   // grey: no call and no leaning
const SIDE_ONLY_COLOUR = "#C5D3E3";   // blue-grey: called or leaning to a side whose team no page of this run names
const RUN_FPS = 30000 / 1001;         // the app rewrites every upload at 29.97 fps (scripts/app.py TARGET_FPS)
const STRIP_MIN_PX = 44;              // a short rally's block still holds its number and length
const MATCHES_INDEX = "matches/index.json";   // the sample matches (scripts/export_site.py copies demo/matches/)

// "A" or "B" on each side of the net in a clip's rally log, from its racket hits: each hit by a named player
// (team_A_left...) is a vote for that team on the hit's side. One number decides both sides: A's lead on the near side
// minus its lead on the far side (positive: A near). null for both when the hits do not say.
function sideTeams(events) {
  let nearA = 0;
  for (const row of events.rows) {
    const team = /^team_([AB])_/.exec(row.who || "");
    if (team && row.event === "contact" && row.surface === "racket" && (row.side === "near" || row.side === "far")) {
      nearA += (team[1] === "A" ? 1 : -1) * (row.side === "near" ? 1 : -1);
    }
  }
  if (nearA === 0) {
    return { near: null, far: null };
  }
  return nearA > 0 ? { near: "A", far: "B" } : { near: "B", far: "A" };
}

// The side a point is called for or leans to, that side's team, and the verdict: "called" (decided, so 0.90 or
// above), "leans" (not called, with a leaning), "side" (either, but no team named on that side) or "cant" (no call
// and no leaning).
function rallyFacts(call, teams) {
  const said = !call ? null : call.decision !== "abstain" ? call.decision : (call.leaning || "").split(" ")[0];
  const side = said === "near" || said === "far" ? said : null;
  const team = side ? teams[side] : null;
  const verdict = !side ? "cant" : !team ? "side" : call.decision !== "abstain" ? "called" : "leans";
  return { side, team, verdict };
}

// The point's call of one rally of the log: the outcome row inside its frames, and its rally_outcome call.
function rallyPointCall(events, rally) {
  const outcome = events.rows.find((row) => row.event === "outcome" && rally.start <= row.frame && row.frame <= rally.end);
  return outcome ? outcome.calls.find((call) => call.kind === "rally_outcome") || null : null;
}

// One entry per rally of a clip's log: its clip, start (clip frame), length (s), hits, bounces, the point's call and
// rallyFacts.
function matchRallies(clip, clipIndex, events) {
  const stats = events.rally_stats || { fps: clip.fps, rallies: [] };
  const teams = sideTeams(events);
  return stats.rallies.map((rally) => {
    const last = rally.steps.length ? rally.steps[rally.steps.length - 1] : null;
    const call = rallyPointCall(events, rally);
    return { clip, clipIndex, start: rally.start, seconds: (rally.end - rally.start) / stats.fps,
             hits: last ? last.hits.A + last.hits.B + (last.hits["?"] || 0) : 0,
             bounces: last ? last.bounces.near + last.bounces.far : 0, call, ...rallyFacts(call, teams) };
  });
}

// Every rally of the clips, in their order (each clip's events.json fetched once).
async function loadMatchRallies(clips) {
  const events = await Promise.all(clips.map((clip) => loadJson(`${clip.base || ""}data/${clip.id}/events.json`)));
  return clips.flatMap((clip, k) => matchRallies(clip, k, events[k]));
}

// A rally log's point call as the page data's builder reads it (padel.viz.events_data.leaning): the outcome's decision
// and confidence; its leaning the stated winner ("far wins"), none for a call made without evidence (version 1.1).
function logPointCall(outcome) {
  const evidence = outcome.evidence || {};
  return { kind: "rally_outcome", decision: outcome.decision, confidence: outcome.confidence,
           leaning: evidence.no_call ? null : `${evidence.winner_if_called || "?"} wins` };
}

// Session Q: a run's match from its event log (event_log.json: every rally it logged, one per live shot), in time
// order. The app cuts a clip page for its longest rallies only (the 3 longest), so a rally is joined to its clip by
// the shot's id where there is one: the clip opens it, and its page data name the team on each side. Hits and bounces
// are the log's racket and floor contacts, as rally_stats counts them; the length runs from its first frame to its last.
async function logMatchRallies(log, clips) {
  const events = await Promise.all(clips.map((clip) => loadJson(`${clip.base || ""}data/${clip.id}/events.json`)));
  const logs = Object.values(log.shots).sort((a, b) => a.start_frame - b.start_frame);
  return logs.map((rally) => {
    const k = clips.findIndex((clip) => clip.shot_id === rally.shot_id);
    const call = logPointCall(rally.outcome);
    const contacts = (surface) => rally.events.filter((e) => e.type === "contact" && e.surface === surface).length;
    return { clip: k >= 0 ? clips[k] : null, clipIndex: k, start: rally.start_frame,
             seconds: (rally.end_frame - rally.start_frame) / RUN_FPS, hits: contacts("racket"), bounces: contacts("floor"),
             call, ...rallyFacts(call, k >= 0 ? sideTeams(events[k]) : { near: null, far: null }) };
  });
}

// A run's or a sample match's rallies: from its event log when it has one (every rally), else from its clips.
async function loadRunRallies(base, clips) {
  const response = await fetch(`${base}event_log.json`);
  return response.ok ? logMatchRallies(await response.json(), clips) : loadMatchRallies(clips);
}

// The scoreboard's numbers and the totals row's: kept apart, never added.
function matchSummary(rallies) {
  const score = { A: { called: 0, leans: 0 }, B: { called: 0, leans: 0 }, cant: 0, side: 0 };
  for (const rally of rallies) {
    if (rally.verdict === "cant" || rally.verdict === "side") {
      score[rally.verdict] += 1;
    } else {
      score[rally.team][rally.verdict] += 1;
    }
  }
  const lengths = rallies.map((rally) => rally.seconds);
  return { score, rallies: rallies.length, shots: rallies.reduce((n, rally) => n + rally.hits, 0),
           bounces: rallies.reduce((n, rally) => n + rally.bounces, 0), longest: lengths.length ? Math.max(...lengths) : 0,
           average: lengths.length ? lengths.reduce((a, b) => a + b, 0) / lengths.length : 0 };
}

// "#ffb703" at an alpha, as rgba().
function tint(hex, alpha) {
  const [r, g, b] = [1, 3, 5].map((k) => parseInt(hex.slice(k, k + 2), 16));
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

// A rally block's fill: its team's colour when called, light when it only leans, grey otherwise.
function rallyColour(rally) {
  if (rally.verdict === "cant") {
    return CANT_TELL_COLOUR;
  }
  if (rally.verdict === "side") {
    return SIDE_ONLY_COLOUR;
  }
  const colour = TEAM_COLOURS[`team_${rally.team}`];
  return rally.verdict === "called" ? colour : tint(colour, LEAN_TINT_ALPHA);
}

// The block's tooltip: "Rally 3 · 0:17 · Likely won by dark shirts" (session T: a leaning's number is in the rally's own
// point card), "Rally 3 · 0:17 · Called for dark shirts · 0.94"; "... · no clip page" for a rally without one.
function rallyWords(rally, number) {
  const who = rally.verdict === "side" ? `${rally.side} side (team not named)` :
    rally.team ? TEAM_WORDS[rally.team].toLowerCase() : "";
  const called = rally.call && rally.call.decision !== "abstain";
  const call = rally.verdict === "cant" ? "Can't tell" : called ? `Called for ${who} · ${confidenceText(rally.call)}` :
    `Likely won by ${who}`;
  return `Rally ${number} · ${clock(rally.seconds)} · ${call}${rally.clip ? "" : " · no clip page"}`;
}

function teamName(letter) {
  const name = element("span", "sb-team");
  const dot = element("span", "team-dot");
  dot.style.background = TEAM_COLOURS[`team_${letter}`];
  name.append(dot, TEAM_WORDS[letter]);
  return name;
}

// The scoreboard: one row per team (called, likely), "Can't tell" under them; each column's swatch is the strip's colour
// for it, so the strip needs no legend. Session T: "Likely" for the points it only leans on, as everywhere on the page.
function scoreboard(summary) {
  const board = element("div", "scoreboard");
  const head = (words, kind) => {
    const cell = element("span", `sb-head ${kind}`);
    cell.append(element("span", `sb-key ${kind}`), words);
    return cell;
  };
  board.append(element("span", "sb-corner"), head("Called", "called"), head("Likely", "leans"));
  for (const letter of ["A", "B"]) {
    board.append(teamName(letter), element("span", "sb-num called", String(summary.score[letter].called)),
                 element("span", "sb-num leans", String(summary.score[letter].leans)));
  }
  const cant = element("p", "sb-cant");
  cant.append(element("span", "sb-key cant"), "Can't tell ", element("strong", "sb-num cant", String(summary.score.cant)));
  const info = infoTip(`${CALLED_RULE}. A likely winner is not a called point, so the numbers are never added into ` +
    "one score.");
  cant.append(info);
  board.append(cant);
  if (summary.score.side) {           // a run's rallies without a clip page: the side is called or leaned to, no team
    const side = element("p", "sb-cant");
    side.append(element("span", "sb-key side"), "Team not named ", element("strong", "sb-num side",
      String(summary.score.side)), infoTip("The referee calls a side, or finds one likely, on these rallies, but the app cuts a " +
      "clip page only for a run's longest rallies, and only a page names the team on each side."));
    board.append(side);
  }
  return board;
}

// The strip: one block per rally in time order, as wide as the rally is long, numbered, its length under the number.
function rallyStrip(rallies, onPick, current) {
  const strip = element("div", "strip");
  rallies.forEach((rally, k) => {
    const block = element("button", `strip-block ${rally.verdict}${rally === current ? " current" : ""}` +
                                    `${rally.clip ? "" : " no-clip"}`);
    block.type = "button";
    block.style.flexGrow = String(rally.seconds);
    block.style.minWidth = `${STRIP_MIN_PX}px`;
    block.style.background = rallyColour(rally);
    block.dataset.verdict = rally.verdict;
    block.dataset.team = rally.team || "";
    block.title = rallyWords(rally, k + 1);
    block.setAttribute("aria-label", block.title);
    block.append(element("span", "strip-number", String(k + 1)), element("span", "strip-length", clock(rally.seconds)));
    if (rally.clip) {                 // a rally without a clip page has nothing to open
      block.addEventListener("click", () => onPick(rally));
    } else {
      block.setAttribute("aria-disabled", "true");
    }
    strip.append(block);
  });
  return strip;
}

function totalsText(summary) {
  return `Shots ${summary.shots} · Bounces ${summary.bounces} · Longest ${clock(summary.longest)} · ` +
    `Average ${clock(summary.average)}`;
}

// A match's summary: its title and facts, the scoreboard, the strip and the totals. match: { title, facts, rallies }.
function matchBlock(match, onPick, current = null) {
  const block = element("section", "match card");
  const head = element("div", "match-head");
  head.append(element("h2", "match-title", match.title), element("p", "match-facts", match.facts));
  const summary = matchSummary(match.rallies);
  const body = element("div", "match-body");
  body.append(scoreboard(summary), rallyStrip(match.rallies, onPick, current));
  block.append(head, body, element("p", "match-totals", totalsText(summary)));
  return block;
}

// An ⓘ with its explanation (opens on hover, focus and tap: wireTips).
function infoTip(text) {
  const info = element("button", "info");
  info.type = "button";
  info.setAttribute("aria-label", text);
  info.append("ⓘ", element("span", "tip", text));
  return info;
}

// "3 rallies · 2:51 of video": the facts line of a match of demo clips.
function clipsFacts(clips, rallies) {
  const seconds = clips.reduce((n, clip) => n + clipSeconds(clip), 0);
  return `${rallies.length} ${rallies.length === 1 ? "rally" : "rallies"} · ${clock(seconds)} of video`;
}

// "3:02 analysed · 9 rallies": a whole upload's facts line.
function runFacts(seconds, rallies) {
  const analysed = seconds ? `${clock(seconds)} analysed · ` : "";
  return `${analysed}${rallies.length} ${rallies.length === 1 ? "rally" : "rallies"} found`;
}

// The demo's own clips as matches, each in time order: Rotterdam's (dev and eval) and Kuwait's.
function demoMatches(clips) {
  const groups = new Map();
  clips.forEach((clip) => {
    if (!clip.synthetic) {
      const place = clipPlace(clip);
      groups.set(place, [...(groups.get(place) || []), clip]);
    }
  });
  return [...groups.entries()].map(([place, group]) => ({
    title: place, clips: group.sort((a, b) => a.source_start_frame - b.source_start_frame) }));
}

// The viewer's match on top (a run, or a sample match): the current rally's block outlined; a block opens its rally.
function renderMatchView() {
  const view = byId("match-view");
  view.hidden = !state.match;
  if (!state.match) {
    return;
  }
  const current = state.match.rallies.find((rally) => rally.clip && rally.clip.id === state.clip.id) || null;
  view.replaceChildren(matchBlock(state.match, (rally) => openClip(rally.clipIndex, true), current));
}

// ------------------------------------------------------------ the point, said plainly (session S)
// Who won, from the rally log's own point call (events.json's rallies[].outcome, in the default calls version): the
// team by its side (its colour dot is its shirts); "Called" at 0.90 or above, "Likely" below (session T: who won first,
// the number in the card's ⓘ in plain words), or "Can't tell" with the piece that was not seen; the rule in a few
// words. Version 1.1's rule is named from its end reason and its deciding contact's surface; version 1.3's evidence
// carries its own words.
const POINT_RULE_WORDS = { double_bounce: "Double bounce, {side} side", net: "Into the net",
                           own_floor: "Fell on the hitter's side", own_fence: "Hit their own fence",
                           wall_first: "Hit their {wall} before bouncing", mesh_dead: "Off the fence after its bounce",
                           player_hit: "Hit a player" };
const WALL_WORDS = { glass: "glass", mesh: "fence" };

// The rally log (events.json's rallies) a row belongs to, by its source frame; the clip's only log if it has one.
function rallyLogOf(events, row) {
  const logs = events.rallies || [];
  return logs.find((log) => log.start_frame <= row.source_frame && row.source_frame <= log.end_frame) ||
    (logs.length === 1 ? logs[0] : null);
}

// The rule a log's point call names, in a few words. Version 1.1 (rally.judge's end reasons): "other" is the hitter's
// own floor, or their own fence when the deciding contact is the fence (the brief's mesh rule).
function pointRuleWords(log) {
  const evidence = log.outcome.evidence || {};
  if (evidence.calls_version === "1.3") {
    return evidence.rule;
  }
  const deciding = log.events.find((e) => e.type === "contact" && e.frame === evidence.frame) || {};
  const reason = evidence.end_reason === "other" ? (deciding.surface === "mesh" ? "own_fence" : "own_floor") :
    evidence.end_reason;
  const loser = evidence.winner_if_called === "near" ? "far" : "near";
  return (POINT_RULE_WORDS[reason] || capital(evidence.rule || "")).replace("{side}", loser)
    .replace("{wall}", WALL_WORDS[deciding.surface] || "wall");
}

// An outcome row's words: [the team it goes to or "Can't tell", the call or leaning and the rule (or, for a no call,
// the piece that was not seen)].
function pointWords(row) {
  const call = row.calls.find((c) => c.kind === "rally_outcome");
  const side = !call ? null : call.decision !== "abstain" ? call.decision : (call.leaning || "").split(" ")[0];
  if (side !== "near" && side !== "far") {
    return ["Can't tell", call ? capital(callNote(call)) : "No point call in the log"];
  }
  const log = rallyLogOf(state.events, row);
  const verdict = call.decision !== "abstain" ? "Called" : "Likely";
  return [`${SIDE_WORDS[side]} team`, log && log.outcome ? `${verdict} · ${pointRuleWords(log)}` : verdict];
}

// The chain the point call read, for the card's ⓘ: "Last hit: Far team, right, 0:14; then off the fence, near side,
// 0:15". Version 1.1 reads after the log's last racket hit; version 1.3 names its last real hit, and what it set aside.
function pointChain(row) {
  const log = rallyLogOf(state.events, row);
  if (!log || !log.outcome) {
    return "";
  }
  const evidence = log.outcome.evidence || {};
  const at = (frame) => clock((frame - state.events.source_start_frame) / state.clip.fps);
  const contacts = log.events.filter((e) => e.type === "contact");
  const hit = evidence.last_hit ? contacts.find((e) => e.frame === evidence.last_hit.frame) :
    [...contacts].reverse().find((e) => e.surface === "racket");
  const words = (e) => `${(SURFACE_WHAT[e.surface] || e.surface).toLowerCase()}, ` +
    `${e.side ? `${e.side} side` : "the net"}, ${at(e.frame)}`;
  const read = (evidence.chain ? evidence.chain.map((c) => c.frame) : evidence.contact_frames || [])
    .filter((frame) => !hit || frame !== hit.frame).map((frame) => contacts.find((e) => e.frame === frame))
    .filter(Boolean);
  const parts = [hit ? `Last hit: ${slotName(hit.player_slot)}, ${at(hit.frame)}` : "No hit seen"];
  if (read.length) {
    parts.push(`then ${read.map(words).join("; ")}`);
  }
  for (const aside of evidence.set_aside || []) {
    parts.push(`not read: ${aside.kind === "racket" ? "a hit" : SURFACE_WHAT[aside.kind] || aside.kind} at ` +
               `${at(aside.frame)} (${aside.why})`);
  }
  return parts.join("; ");
}

// Session S: the point's row at its deciding contact's time (the rally log puts it at the log's end, up to seconds
// later), so the feed's message, the timeline's mark and the video's tag appear when the point was decided. A copy of
// the rows, in frame order; the outcome stays after the other rows of its frame.
function withPointAtItsContact(events, clip) {
  if (!events.rows) {
    return events;
  }
  const rows = events.rows.map((row) => {
    const log = row.event === "outcome" ? rallyLogOf(events, row) : null;
    const frame = log && log.outcome && log.outcome.evidence ? log.outcome.evidence.frame : undefined;
    const at = frame === undefined ? -1 : frame - events.source_start_frame;
    return at >= 0 && at < clip.n_frames ? { ...row, frame: at } : row;
  });
  const order = rows.map((row, k) => [row, k]).sort((a, b) => a[0].frame - b[0].frame || a[1] - b[1]);
  return { ...events, rows: order.map(([row]) => row) };
}

// ------------------------------------------------------------ the summary cards (session O)
// Session Q: smaller cards: a value, one short line under it, and the explanation in the card's ⓘ (hidden when there
// is none). Each summary returns [value, line, side (for the team's dot) or null, explanation or ""].

function setStat(name, value, note, side = null, tip = "") {
  byId(`sum-${name}-value`).textContent = value;
  byId(`sum-${name}-note`).textContent = note;
  byId(`sum-${name}-tip`).textContent = tip;
  byId(`sum-${name}-info`).hidden = !tip;
  const dot = byId(`sum-${name}-dot`);
  const colour = side ? sideColour(side) : null;
  dot.hidden = !colour;
  if (colour) {
    dot.style.background = colour;
  }
}

// Why a call has no leaning, in a few words (the data's reason where no shorter form is known).
const NO_CALL_WORDS = { "not seen: lands in box": "didn't see where it landed" };

// The piece a call with no leaning was missing: "didn't see where it landed".
function missingPiece(call) {
  const note = callNote(call);
  return NO_CALL_WORDS[note] || note;
}

// ------------------------------------------------------------ the serve, what was seen first (session T)
// The card leads with what was seen, then the verdict on its own line. "Serve detected" only for the rally log's serve
// that the page's own-bounce test passes (session L: the serve block's "Server's own bounce: seen" line); a logged
// serve the test flags ("looks like a return") is said to be the return it looks like; a logged serve the test could
// not check (its bounce before the clip, or no line) is "Serve logged"; a serve only the test found is "not in the
// log" and not judged. The serve's checks and numbers are the data's, unchanged; a leaning's number is in the ⓘ.
const OWN_BOUNCE = "Server's own bounce: ";
const SERVE_WORDS = { legal: "good", fault: "fault", let: "a let" };
const SERVE_NOUNS = { legal: "good", fault: "a fault", let: "a let" };      // "the serve is real and a fault"
// The serve's scored record, from docs/results/eval.md ("The brief contrasts ...") and README section 7: none of the 8
// serve calls the eval labels can score (its four checks and its verdict) is made at 0.90; answered by its leaning,
// 5 of 8 are right.
const SERVE_RECORD = "On the labelled held-out rallies, none of the serve's 8 scored calls (its four checks and its " +
  "verdict) was made at 0.90; what they found likely was right 5 of 8 times.";
const SERVE_RULE = "We call a serve good or a fault only when we are at least 90% sure.";

// "seen" (the test passes), "return" (it flags the hit) or "untested", from the serve block's own-bounce line.
function ownBounceTest(block) {
  const line = ((block || {}).lines || []).find((l) => l.text.startsWith(OWN_BOUNCE));
  if (line && line.text.startsWith(`${OWN_BOUNCE}seen`)) {
    return "seen";
  }
  return line && line.text.includes("looks like a return") ? "return" : "untested";
}

// The verdict's line on the card: "Called good · 0.93", "Likely fault, not called" or "Can't tell: <missing piece>".
function serveVerdictWords(call) {
  if (call.decision !== "abstain") {
    return `Called ${SERVE_WORDS[call.decision] || call.decision} · ${confidenceText(call)}`;
  }
  return call.leaning ? `Likely ${SERVE_WORDS[call.leaning] || call.leaning}, not called` :
    `Can't tell: ${missingPiece(call)}`;
}

// The verdict's number in plain words, for the ⓘ: the chance that the serve is real and has that verdict.
function serveNumberWords(call) {
  const word = SERVE_NOUNS[call.decision !== "abstain" ? call.decision : call.leaning] || call.leaning;
  if (call.decision === "abstain" && !call.leaning) {
    return `Can't tell: ${missingPiece(call)}.`;
  }
  const ifReal = call.leaning_p !== undefined ? ` (${call.leaning_p.toFixed(2)} if it is real)` : "";
  return `The chance that the serve is real and ${word} is ${confidenceText(call)}${ifReal}.`;
}

// The serves the own-bounce test found that the log does not have as its serve, for the ⓘ.
function foundServeWords(rows) {
  return rows.map((row) => `A serve at ${clock(row.frame / state.clip.fps)} (${slotName(row.slot)}) is also found by ` +
    `its own bounce, ${row.before_log ? "before the rally log starts" : "but the rally log has it only as a hit"}, so ` +
    "it isn't judged.");
}

// The serve card: [value, line, side for the team's dot, ⓘ, the verdict's line or ""].
function serveSummary() {
  const serve = logRows().find((row) => row.event === "serve");
  const found = state.events.rows.filter((row) => row.event === "found_serve");
  if (!serve) {
    return found.length ? ["Serve not in the log", `${clock(found[0].frame / state.clip.fps)} · ${slotName(found[0].slot)}`,
                           found[0].slot.split("_")[0], "The page's own-bounce test finds this serve, but the rally log " +
                           "does not have it, so it isn't judged or scored.", "Not judged"] :
      ["Serve not seen", "None in the rally log", null, "The clip may start with the rally under way.", ""];
  }
  const verdict = serve.calls.find((call) => call.kind === "serve");
  const at = clock(serve.frame / state.clip.fps);
  const test = ownBounceTest(state.events.serve_block);
  if (test === "return") {
    const judged = !verdict ? "" : verdict.decision === "abstain" && !verdict.leaning ?
      `The rally log takes that hit as its serve: ${serveVerdictWords(verdict).toLowerCase()}.` :
      `The rally log takes that hit as its serve: ${serveVerdictWords(verdict).toLowerCase()}. ${serveNumberWords(verdict)}`;
    return [found.length ? "Serve not in the log" : "Serve not seen",
            `The first hit logged, at ${at}, looks like the return${found.length ? "" : "; the serve wasn't seen"}`, null,
            ["The ball came over the net just before that hit.", ...foundServeWords(found), judged].filter(Boolean)
              .join(" "), ""];
  }
  const server = state.people.get(serve.who);
  const tip = [SERVE_RULE, verdict ? serveNumberWords(verdict) : "", test === "untested" ?
    "The page's own-bounce test couldn't check this hit, so the card says logged, not detected." : "",
               ...foundServeWords(found), SERVE_RECORD].filter(Boolean).join(" ");
  return [test === "seen" ? "Serve detected" : "Serve logged", `${at} · ${personName(serve.who)}`,
          server ? server.split("_")[0] : null, tip, verdict ? serveVerdictWords(verdict) : "No verdict in the log"];
}

// The serve card's verdict line, under its value: "Good or fault: <verdict>", hidden when there is none.
function setServeVerdict(words) {
  const line = byId("sum-serve-verdict");
  line.hidden = !words;
  line.replaceChildren(...(words ? [element("span", "verdict-label", "Good or fault: "), words] : []));
}

function pointSummary() {
  const outcome = logRows().find((row) => row.event === "outcome");
  const call = outcome ? outcome.calls.find((c) => c.kind === "rally_outcome") : null;
  if (!call) {
    return ["Can't tell", "No point call in the log", null, ""];
  }
  // Session S: the team, then the call or the leaning and the rule. Session T: "Far team won the point", and the ⓘ
  // says in plain words what the reading rests on and how sure it is.
  const [team, line] = pointWords(outcome);
  const side = team === "Can't tell" ? null : team.split(" ")[0].toLowerCase();
  return [team === "Can't tell" ? team : `${team} won the point`, line, side, pointTip(outcome, call)];
}

// Session T: the point's ⓘ. The rule; the contacts the reading rests on, with their times; the chance that all of them
// are real, which is the call's confidence (version 1.1 multiplies their p, and for a double bounce P(side) too); why
// it is low; and how often the likely winner was right. With no leaning, the chain the rule read (session S).
const POINT_RULE = "We call a point only when we are at least 90% sure.";
// From docs/point_diagnosis_s.md ("Who hit and where it landed"): on the 5 labelled dev rallies, 6 of the 19 logged
// hits and 9 of the 19 logged floor contacts have no labelled contact.
const FALSE_CONTACTS = "on the labelled dev rallies, 6 of 19 logged hits and 9 of 19 logged floor contacts";
// From docs/results/eval_v1_1.md (version 1.1, the page's default): eval, 6 of its 7 leanings right; dev, 1 of its 3.
const POINT_RECORD = "On the labelled rallies, the likely winner was right 7 of 10 times.";

function pointTip(row, call) {
  const log = rallyLogOf(state.events, row);
  const evidence = (log && log.outcome && log.outcome.evidence) || {};
  const frames = evidence.chain ? evidence.chain.map((c) => c.frame) : evidence.contact_frames || [];
  const contacts = frames.map((frame) => log.events.find((e) => e.type === "contact" && e.frame === frame))
    .filter(Boolean);
  if ((call.decision === "abstain" && !call.leaning) || !contacts.length) {
    const chain = pointChain(row);
    return chain ? `${POINT_RULE} ${chain}.` : POINT_RULE;
  }
  const at = (frame) => clock((frame - state.events.source_start_frame) / state.clip.fps);
  const sides = evidence.end_reason === "double_bounce" ? " and on their side of the net" : "";
  const chance = `The chance that all of them are real${sides} is ${confidenceText(call)}`;
  const count = `${contacts.length} ${contacts.length === 1 ? "contact" : "contacts"}`;
  const rests = `This reading rests on ${count}: ${listWords(contacts.map((e) => contactPhrase(e, at)))}.`;
  if (call.decision !== "abstain") {
    return `${POINT_RULE} ${rests} ${chance}.`;
  }
  return `${POINT_RULE} ${rests} ${chance}, because the contact finder still logs some that aren't real ` +
    `(${FALSE_CONTACTS}). ${POINT_RECORD}`;
}

// A rally-log contact in a few words: "a hit by Far team, right, at 0:14", "a bounce on the near side at 0:15", "the
// ball off the fence on the near side at 0:15".
function contactPhrase(e, at) {
  const side = e.side ? ` on the ${e.side} side` : "";
  const what = { racket: `a hit by ${slotName(e.player_slot)},`, floor: `a bounce${side}`,
                 glass: `the ball off the glass${side}`, mesh: `the ball off the fence${side}`, net: "the net",
                 player: `the ball hitting ${slotName(e.player_slot)},` }[e.surface] || `a contact${side}`;
  return `${what} at ${at(e.frame)}`;
}

// "a", "a and b", "a, b and c".
function listWords(items) {
  return items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;
}

// The rally log's counts at its last step (events.json's rally_stats, counted when the page data were built).
function lastSteps() {
  const rallies = (state.events.rally_stats || { rallies: [] }).rallies;
  return rallies.filter((rally) => rally.steps.length).map((rally) => rally.steps[rally.steps.length - 1]);
}

function shotsSummary() {
  const hits = { A: 0, B: 0, "?": 0 };
  for (const step of lastSteps()) {
    for (const key of Object.keys(hits)) {
      hits[key] += step.hits[key] || 0;
    }
  }
  const total = hits.A + hits.B + hits["?"];
  const parts = ["A", "B"].filter((letter) => hits[letter]).map((letter) =>
    `${teamSide(letter) ? capital(teamSide(letter)) : `Team ${letter}`} ${hits[letter]}`);
  if (hits["?"]) {
    parts.push(`unknown ${hits["?"]}`);
  }
  return [`${total} ${total === 1 ? "hit" : "hits"}`, parts.join(" · ") || "None", null,
          hits["?"] ? "" : "Racket hits by the team on each side of the net."];
}

function bouncesSummary() {
  const total = lastSteps().reduce((sum, step) => sum + step.bounces.near + step.bounces.far, 0);
  const calls = logRows().flatMap((row) => row.calls.filter((call) => call.kind === "in_out"));
  const count = (test) => calls.filter(test).length;
  const called = ["in", "out"].map((d) => [d, count((c) => c.decision === d)]).filter(([, n]) => n)
    .map(([d, n]) => `${n} ${d}`);
  const leans = ["in", "out"].map((d) => [d, count((c) => c.decision === "abstain" && c.leaning === d)])
    .filter(([, n]) => n).map(([d, n]) => `${n} likely ${d}`);
  return [String(total), [called.length ? `Called ${called.join(", ")}` : "None called", ...leans].join(" · "), null,
          `Floor bounces. ${IN_OUT_RULE} ${IN_OUT_RECORD}`];
}

// Session T: the in/out's rule and its scored record, from docs/results/eval_v1_1.md ("In/out on floor bounces the
// rally shows were in": 0 called of 31; leans in on 30 of 31).
const IN_OUT_RULE = "We call in or out only when we are at least 90% sure; below that the page says what is likely, " +
  "and the feed's tooltip gives its number.";
const IN_OUT_RECORD = "On the labelled held-out rallies, of 31 floor bounces the rally shows were in, it found in " +
  "likely on 30 and called none.";

function lengthSummary() {
  const rallies = (state.events.rally_stats || { rallies: [] }).rallies;
  if (!rallies.length) {
    return ["–", "No rally in the log", null, ""];
  }
  const fps = state.events.rally_stats.fps;
  const seconds = rallies.reduce((sum, rally) => sum + (rally.end - rally.start) / fps, 0);
  const span = rallies.length === 1 ? `Logged ${clock(rallies[0].start / fps)} to ${clock(rallies[0].end / fps)}: ` +
    "from the rally log's first event to its last." : `${rallies.length} rallies in the log.`;
  return [clock(seconds), "", null, span];
}

function renderSummary() {
  if (state.events.status === "pending") {
    for (const name of ["serve", "point", "shots", "bounces", "length"]) {
      setStat(name, "–", "Pending", null, "The pipeline has not written a rally log for this clip yet.");
    }
    setServeVerdict("");
    return;
  }
  const [value, note, side, tip, verdict] = serveSummary();
  setStat("serve", value, note, side, tip);
  setServeVerdict(verdict);
  setStat("point", ...pointSummary());
  setStat("shots", ...shotsSummary());
  setStat("bounces", ...bouncesSummary());
  setStat("length", ...lengthSummary());
}

// The legend under the video names each team by its side in this rally, in its colour.
function renderLegend() {
  for (const [id, side] of [["a", "near"], ["b", "far"]]) {
    const colour = sideColour(side);
    byId(`legend-team-${id}`).hidden = !colour;
    if (colour) {
      byId(`legend-team-${id}`).style.background = colour;
    }
    byId(`legend-team-${id}-text`).textContent = `${side} team`;
  }
}

// Advanced: the version line, the clip's raw files and the players' ids.
function renderAdvanced(base) {
  const meta = state.events.meta || {};
  const commit = ((meta.code || {}).commit || "").slice(0, 7);
  byId("version-line").textContent = `${state.clip.title} · ${state.clip.split_label || state.clip.split} · calls ` +
    `version ${state.events.calls_version || "1.0"} · page data built ${meta.created_utc || "?"}` +
    `${commit ? ` from commit ${commit}` : ""} · scouting scope: ${(state.scouting || {}).scope || "this clip"}`;
  byId("json-links").replaceChildren("Raw files: ", ...["overlay.json", "events.json", "scouting.json"].flatMap(
    (name, k) => {
      const link = element("a", "", name);
      link.href = base + name;
      return k ? [", ", link] : [link];
    }));
  byId("player-ids-body").replaceChildren(...[...state.people.entries()].map(([name, slot]) => {
    const tr = document.createElement("tr");
    tr.append(element("td", "", slotName(slot)), element("td", "mono", `${name} (slot ${slot})`));
    return tr;
  }));
}

// Session Q: an ⓘ opens its explanation on hover and focus (style.css) and on a tap: a tap toggles it, and a tap
// anywhere else closes the open ones.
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

async function init() {
  showLiveAppLink();
  showFooterLinks();
  wireTips();
  const { clips } = await loadJson("data/clips.json");
  state.demoClips = clips;          // session Q: the page's own clips (a sample match brings its own)
  wireControls();
  setClips(clips);
  wireNavigation();
  renderClipCards();
  if (inRun()) {
    state.match = await runMatch();   // session Q: a run's page opens on its match
  }
  await route();
}

function showLoadError(error) {
  const banner = document.createElement("p");
  banner.className = "banner error";
  banner.textContent = `Could not load the demo data (${error.message}). Serve this folder with ` +
    "python -m http.server: opening the file directly blocks fetch.";
  document.body.prepend(banner);
  console.error(error);
}

init().catch(showLoadError);
