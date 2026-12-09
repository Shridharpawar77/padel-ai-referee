"use strict";
// The results page of a run (the demo's viewer, served by scripts/app.py): one line on the whole-rally fit, which
// runs in the background after the results open (scripts/run_fit.py). Until it is ready the side view and the
// 3D view show the checked flights; then a reload offers the fit under "Flights", as on the demo page. Session O:
// the line says "a finer view of the ball's flight" for the whole-rally fit.

const FIT_POLL_MS = 10000;

async function showFit() {
  const line = document.getElementById("fit-status");
  const response = await fetch(`/api/status/${line.dataset.id}`);
  if (!response.ok) {
    return;
  }
  const fit = (await response.json()).fit;
  // Session Q: one short line each (the full words in the line's tooltip).
  if (fit === null || fit.state === "running") {
    const limit = fit ? Math.round(fit.limit_s / 60) : 15;
    line.textContent = `A finer flight view is being worked out (up to ${limit} min a rally).`;
    line.title = "A fit of the whole rally, a preview; until it is ready the side view and the 3D view show the " +
      "checked flights.";
    setTimeout(showFit, FIT_POLL_MS);
    return;
  }
  const clips = Object.values(fit.clips);
  const shown = clips.filter((clip) => clip.state === "shown").length;
  const partial = clips.filter((clip) => clip.state === "shown" && !clip.finished).length;
  line.textContent = shown === 0 ? "No finer flight view in time: the side view shows the checked flights." :
    `A finer flight view is ready on ${shown} of ${clips.length} rall${clips.length === 1 ? "y" : "ies"}` +
    `${partial ? ` (${partial} in part)` : ""}: reload to see it.`;
  line.title = "A fit of the whole rally, a preview, not scored.";
}

showFit();
