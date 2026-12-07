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
  if (fit === null || fit.state === "running") {
    const limit = fit ? Math.round(fit.limit_s / 60) : 15;
    line.textContent = "A finer view of the ball's flight (a fit of the whole rally, a preview) is still being " +
      `worked out, up to ${limit} minutes per rally; until then the side view and the 3D view show the checked ` +
      "flights.";
    setTimeout(showFit, FIT_POLL_MS);
    return;
  }
  const clips = Object.values(fit.clips);
  const shown = clips.filter((clip) => clip.state === "shown").length;
  const partial = clips.filter((clip) => clip.state === "shown" && !clip.finished).length;
  line.textContent = shown === 0 ? "The finer view of the ball's flight finished no flight within its time " +
    "limit: the side view shows the checked flights." : `The finer view of the ball's flight is ready on ${shown} ` +
    `of ${clips.length} rall${clips.length === 1 ? "y" : "ies"}${partial ? ` (${partial} covering part of the ` +
    "rally)" : ""}: reload the page to see it.`;
}

showFit();
