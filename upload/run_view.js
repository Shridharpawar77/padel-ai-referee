"use strict";
// The results page of a run (the demo's viewer, served by scripts/app.py): one line on the whole-rally fit, which
// runs in the background after the results open (scripts/run_fit.py). Until it is ready the side view and the
// 3D view show the checked flights; then a reload offers the fit under "Flights", as on the demo page.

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
    line.textContent = "The whole-rally fit is running in the background (each clip up to " +
      `${limit} minutes); until it is ready the side view and the 3D view show the checked flights.`;
    setTimeout(showFit, FIT_POLL_MS);
    return;
  }
  const clips = Object.values(fit.clips);
  const shown = clips.filter((clip) => clip.state === "shown").length;
  const partial = clips.filter((clip) => clip.state === "shown" && !clip.finished).length;
  line.textContent = shown === 0 ? "The whole-rally fit finished no flight within its time limit: the side view " +
    "shows the checked flights." : `The whole-rally fit is ready on ${shown} of ${clips.length} clip` +
    `${clips.length === 1 ? "" : "s"}${partial ? ` (${partial} cover part of their rally)` : ""}: reload the ` +
    "page to see it under \"Flights\".";
}

showFit();
