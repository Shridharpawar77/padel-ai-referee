// The page's 3D view (session I). The same flights, inferred arcs and contacts as the side view, with the same
// rules (solid flights that passed every physics check, a hollow circle where the tracker picked the ball up
// mid-air, dashed inferred arcs, contacts in the event log's colours, rejected flights in grey only with "show
// rejected flights"), drawn in 3D through a simple pinhole camera on a plain canvas: no library, no CDN. Session
// K3: it follows the side view's "Flights" switch (checked flights or the whole-rally fit, with its turns).
// Closed by default; the "3D view" button beside the side view opens it.
//
// Views: "broadcast camera" projects through the camera fitted nearest the current frame (overlay.json's
// view3d.cameras, padel.viz.view3d), so the court lines up with the video; "side" and "top" look at the court's
// centre from the side and from above. Dragging orbits around the court's centre; "reset view" goes back to the
// broadcast camera. Court metres: x across (0 to 10), y along (0 at the near end), z up.
//
// Loaded before app.js; it uses app.js's state and helpers only when called.

const VIEW3D_TARGET_M = [5, 10, 1];         // orbit views look at the court's centre, 1 m up
// Orbit presets: azimuth from +x (towards the right side wall), elevation above the floor, distance (m). Both put
// the near end on the left, as the side view does.
const VIEW3D_PRESETS = {
  side: { azimuthDeg: 0, elevationDeg: 8, distanceM: 34 },
  top: { azimuthDeg: 0, elevationDeg: 89.5, distanceM: 34 },
};
const VIEW3D_FOCAL_SHARE = 1.4;            // orbit lens: focal length 1.4 x the canvas width, about the broadcast's
const VIEW3D_DEG_PER_PX = 0.4;             // dragging 100 px turns the view 40 degrees
const VIEW3D_ELEVATION_DEG = [2, 89.5];    // orbit limits: never under the floor, never exactly overhead
const VIEW3D_MIN_DEPTH_M = 0.5;            // a point closer to the camera than this is not drawn
const VIEW3D_COLOURS = { background: "#14213d", floor: "#1d4e89", line: "#ffffff", post: "#888888",
                         glass: "rgba(0, 220, 255, 0.10)", glassEdge: "rgba(0, 220, 255, 0.35)",
                         mesh: "rgba(255, 0, 200, 0.07)", meshEdge: "rgba(255, 0, 200, 0.30)",
                         shadow: "rgba(0, 0, 0, 0.45)" };

const view3d = { mode: "broadcast", azimuthDeg: 0, elevationDeg: 20, distanceM: 30, drag: null };

function v3sub(a, b) { return a.map((v, k) => v - b[k]); }
function v3dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
function v3cross(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
function v3unit(a) { const n = Math.hypot(...a); return a.map((v) => v / n); }

// A circle at a canvas point (px): filled, or hollow with a 2 px edge.
function circlePx(ctx, [x, y], radius, colour, hollow = false) {
  ctx.beginPath();
  ctx.arc(x, y, radius, 0, 2 * Math.PI);
  if (hollow) {
    ctx.strokeStyle = colour;
    ctx.lineWidth = 2;
    ctx.stroke();
  } else {
    ctx.fillStyle = colour;
    ctx.fill();
  }
}

// The ok camera sample nearest a clip frame (view3d.cameras: f_px, R court -> camera, t in metres).
function nearestCamera(frame) {
  return state.overlay.view3d.cameras.reduce((best, cam) =>
    (Math.abs(cam.frame - frame) < Math.abs(best.frame - frame) ? cam : best));
}

// A court point (m) to canvas pixels through the fitted camera, as padel.court.camera.Camera.project, scaled from
// the source frame's 1920 px to the canvas; null behind the camera.
function broadcastProjection(canvas, frame) {
  const view = state.overlay.view3d;
  const cam = nearestCamera(frame);
  const scale = canvas.width / view.image_size_px[0];
  const [cx, cy] = view.principal_point_px;
  return (p) => {
    const [x, y, z] = cam.R.map((row, r) => v3dot(row, p) + cam.t[r]);
    return z < VIEW3D_MIN_DEPTH_M ? null : [scale * (cam.f_px * x / z + cx), scale * (cam.f_px * y / z + cy)];
  };
}

// The orbit camera's eye (m) from its azimuth, elevation and distance around VIEW3D_TARGET_M.
function orbitEye() {
  const az = view3d.azimuthDeg * Math.PI / 180;
  const el = view3d.elevationDeg * Math.PI / 180;
  const offset = [Math.cos(el) * Math.cos(az), Math.cos(el) * Math.sin(az), Math.sin(el)];
  return VIEW3D_TARGET_M.map((v, k) => v + view3d.distanceM * offset[k]);
}

// A court point (m) to canvas pixels through the orbit camera looking at VIEW3D_TARGET_M, z up; null behind it.
function orbitProjection(canvas) {
  const eye = orbitEye();
  const forward = v3unit(v3sub(VIEW3D_TARGET_M, eye));
  const right = v3unit(v3cross(forward, [0, 0, 1]));
  const up = v3cross(right, forward);
  const f = VIEW3D_FOCAL_SHARE * canvas.width;
  return (p) => {
    const d = v3sub(p, eye);
    const depth = v3dot(d, forward);
    return depth < VIEW3D_MIN_DEPTH_M ? null
      : [canvas.width / 2 + f * v3dot(d, right) / depth, canvas.height / 2 - f * v3dot(d, up) / depth];
  };
}

// The broadcast camera when the clip has camera samples, else the orbit camera.
function view3dProjection(canvas, frame) {
  const useBroadcast = view3d.mode === "broadcast" && state.overlay.view3d.cameras.length > 0;
  return useBroadcast ? broadcastProjection(canvas, frame) : orbitProjection(canvas);
}

// A polyline (or a filled polygon) of court points; skipped if any point is behind the camera.
function path3d(ctx, project, points, { closed = false, fill = null } = {}) {
  const px = points.map(project);
  if (px.some((p) => p === null)) {
    return;
  }
  if (fill) {
    ctx.fillStyle = fill;
    ctx.beginPath();
    px.forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
    ctx.closePath();
    ctx.fill();
  }
  drawPolyline(ctx, px, closed);
}

// The floor and its lines, the net (0.92 m at the posts, 0.88 m at the centre) and every glass and mesh panel,
// faint (configs/court.yaml through padel.viz.view3d).
function drawView3dCourt(ctx, project) {
  const view = state.overlay.view3d;
  ctx.lineWidth = 1;
  ctx.strokeStyle = VIEW3D_COLOURS.line;
  path3d(ctx, project, [[0, 0, 0], [10, 0, 0], [10, 20, 0], [0, 20, 0]], { closed: true, fill: VIEW3D_COLOURS.floor });
  ctx.lineWidth = 2;
  for (const line of view.floor_lines_m) {
    path3d(ctx, project, line);
  }
  ctx.strokeStyle = VIEW3D_COLOURS.post;
  path3d(ctx, project, [[0, 10, 0], view.net_m[0]]);
  path3d(ctx, project, [[10, 10, 0], view.net_m[2]]);
  ctx.strokeStyle = VIEW3D_COLOURS.line;
  path3d(ctx, project, view.net_m);
  ctx.lineWidth = 1;
  for (const panel of view.panels) {
    ctx.strokeStyle = panel.material === "glass" ? VIEW3D_COLOURS.glassEdge : VIEW3D_COLOURS.meshEdge;
    path3d(ctx, project, panel.corners_m, { closed: true, fill: VIEW3D_COLOURS[panel.material] });
  }
}

// A filled (ball) or hollow (contact, mid-air start) circle at a court point; with a shadow, a thin line down to
// the floor and a dark dot there, so a reader can tell height from depth.
function dot3d(ctx, project, point, radius, colour, { hollow = false, shadow = false } = {}) {
  const at = project(point);
  if (!at) {
    return;
  }
  if (shadow) {
    const floor = project([point[0], point[1], 0]);
    if (floor) {
      ctx.strokeStyle = VIEW3D_COLOURS.shadow;
      ctx.lineWidth = 1;
      drawPolyline(ctx, [at, floor], false);
      circlePx(ctx, floor, 3, VIEW3D_COLOURS.shadow);
    }
  }
  circlePx(ctx, at, radius, colour, hollow);
}

// A path (one [x, y, z] point per frame from `first`) up to the current frame, fading once it has ended, as the
// side view's drawSidePolyline.
function trail3d(ctx, project, points, first, frame, colour, dash) {
  const upTo = Math.min(frame - first, points.length - 1);
  if (upTo < 1) {
    return;
  }
  ctx.globalAlpha = Math.max(0.1, 1 - Math.max(0, frame - first - (points.length - 1)) / SIDE_TRAIL_FRAMES);
  ctx.strokeStyle = colour;
  ctx.lineWidth = 2;
  ctx.setLineDash(dash);
  path3d(ctx, project, points.slice(0, upTo + 1));
  ctx.setLineDash([]);
  ctx.globalAlpha = 1;
}

// The side view's paths in 3D (app.js's sidePaths, so the "Flights" switch applies): solid paths (and a hollow
// circle at a mid-air start), inferred arcs dashed, rejected paths grey with "show rejected flights"; the ball's
// dot where a solid path covers this frame (session K3: the side view's "ball now" point).
function drawView3dPaths(ctx, project, frame, paths) {
  if (byId("show-rejected").checked) {
    for (const flight of paths.rejected.filter((f) => sideVisible(f, frame))) {
      trail3d(ctx, project, flight.points_m, flight.first, frame, SIDE_REJECTED_COLOUR, []);
    }
  }
  for (const flight of paths.solid.filter((f) => sideVisible(f, frame))) {
    trail3d(ctx, project, flight.points_m, flight.first, frame, BALL_COLOUR, []);
    if (flight.midair) {
      dot3d(ctx, project, flight.points_m[0], 5, BALL_COLOUR, { hollow: true });
    }
  }
  for (const arc of paths.dashed.filter((a) => sideVisible(a, frame))) {
    trail3d(ctx, project, arc.points_m, arc.first, frame, BALL_COLOUR, SIDE_DASH);
  }
  const now = ballNowPoint(paths, frame);
  if (now) {
    dot3d(ctx, project, now, 6, BALL_COLOUR, { shadow: true });
  }
}

// Where a contact sits in 3D: its 3D point if the log has one, a floor bounce on the floor, else a solid path at
// that frame (as the side view's sideContactPoint); null when nothing places it.
function contactPoint3d(row, paths) {
  if (row.court_m && row.court_m.length === 3) {
    return row.court_m;
  }
  if (row.court_m && row.surface === "floor") {
    return [row.court_m[0], row.court_m[1], 0];
  }
  return ballNowPoint(paths, row.frame);
}

// Contacts of the last SIDE_CONTACT_FRAMES, fading, in the event log's colours (the side view's rule).
function drawView3dContacts(ctx, project, frame, paths) {
  for (const [point, alpha] of recentInferredHits(frame)) {      // session L: inferred hits, open markers
    ctx.globalAlpha = alpha;
    dot3d(ctx, project, point, INFERRED_HIT_PX, KIND_COLOURS.hit, { hollow: true });
  }
  ctx.globalAlpha = 1;
  for (const row of logRows()) {
    if (["bounce", "hit", "wall"].includes(row.kind) && row.frame <= frame && frame - row.frame < SIDE_CONTACT_FRAMES) {
      const point = contactPoint3d(row, paths);
      if (point) {
        ctx.globalAlpha = 1 - (frame - row.frame) / SIDE_CONTACT_FRAMES;
        dot3d(ctx, project, point, 7, kindColour(row), { hollow: true });
      }
    }
  }
  ctx.globalAlpha = 1;
}

// Draw the 3D view at a clip frame; nothing while its panel is closed or the clip's data has no view3d block.
function drawView3d(frame) {
  const panel = byId("view3d-panel");
  if (!panel || panel.hidden || !state.overlay || !state.overlay.view3d) {
    return;
  }
  const canvas = byId("view3d");
  const ctx = canvas.getContext("2d");
  const project = view3dProjection(canvas, frame);
  ctx.fillStyle = VIEW3D_COLOURS.background;
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  const paths = sidePaths();
  drawView3dCourt(ctx, project);
  drawView3dPaths(ctx, project, frame, paths);
  drawTurns(ctx, frame, project);
  drawView3dContacts(ctx, project, frame, paths);
  byId("view3d-mode").textContent = view3d.mode === "broadcast" && state.overlay.view3d.cameras.length > 0
    ? "broadcast camera (fitted nearest this frame)" : "orbit (drag to turn)";
}

// A preset view: "broadcast", or an orbit preset ("side", "top").
function setView3d(name) {
  view3d.mode = name === "broadcast" ? "broadcast" : "orbit";
  Object.assign(view3d, VIEW3D_PRESETS[name] || {});
  drawView3d(state.frame);
}

// Leaving the broadcast camera by dragging: an orbit from where that camera stands, so the view does not jump far.
function orbitFromBroadcast() {
  const cam = nearestCamera(state.frame);
  const eye = [0, 1, 2].map((k) => -(cam.R[0][k] * cam.t[0] + cam.R[1][k] * cam.t[1] + cam.R[2][k] * cam.t[2]));
  const offset = v3sub(eye, VIEW3D_TARGET_M);
  view3d.distanceM = Math.hypot(...offset);
  view3d.azimuthDeg = Math.atan2(offset[1], offset[0]) * 180 / Math.PI;
  view3d.elevationDeg = Math.asin(offset[2] / view3d.distanceM) * 180 / Math.PI;
  view3d.mode = "orbit";
}

function dragView3d(event) {
  if (!view3d.drag) {
    return;
  }
  if (view3d.mode === "broadcast" && state.overlay.view3d.cameras.length > 0) {
    orbitFromBroadcast();
  }
  view3d.mode = "orbit";
  view3d.azimuthDeg -= (event.clientX - view3d.drag.x) * VIEW3D_DEG_PER_PX;
  view3d.elevationDeg = Math.min(Math.max(view3d.elevationDeg + (event.clientY - view3d.drag.y) * VIEW3D_DEG_PER_PX,
                                          VIEW3D_ELEVATION_DEG[0]), VIEW3D_ELEVATION_DEG[1]);
  view3d.drag = { x: event.clientX, y: event.clientY };
  drawView3d(state.frame);
}

// The button that opens and closes the panel, the preset and reset buttons, and drag to orbit.
function wireView3d() {
  byId("view3d-toggle").addEventListener("click", () => {
    const panel = byId("view3d-panel");
    panel.hidden = !panel.hidden;
    byId("view3d-toggle").textContent = panel.hidden ? "3D view" : "close 3D view";
    drawView3d(state.frame);
  });
  for (const name of ["broadcast", "side", "top"]) {
    byId(`view3d-${name}`).addEventListener("click", () => setView3d(name));
  }
  byId("view3d-reset").addEventListener("click", () => setView3d("broadcast"));
  const canvas = byId("view3d");
  canvas.addEventListener("pointerdown", (event) => { view3d.drag = { x: event.clientX, y: event.clientY }; });
  canvas.addEventListener("pointermove", dragView3d);
  for (const name of ["pointerup", "pointerleave"]) {
    canvas.addEventListener(name, () => { view3d.drag = null; });
  }
}
