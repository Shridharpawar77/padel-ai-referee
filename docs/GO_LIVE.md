# Going live: your steps

> **The licence question: decided.** 7 Dec: hosted as a free, non-commercial demo, credited on its pages (the
> footer of every page names the models and links to the README's credits). The facts behind it: the pose weights
> the pipeline loads (RTMPose-m body7, from OpenMMLab) state no licence of their own, and four of the seven datasets
> they were trained on (AI Challenger, MPII, PoseTrack18, sub-JHMDB) have research-only terms (SOURCES.md), so no
> licence clearly lets a public server use them; a free, non-commercial demo of this case study is the use most
> likely to be acceptable, but nothing grants it. The other four weights files are MIT or Apache-2.0 and allow it.
> The other ways it could have been solved are below the table (LIMITATIONS.md, 2026-12-08).

Written on 7 Dec 2026 (session M) without an account anywhere: nothing has been deployed yet. Each command below is
one line: copy it, paste it into Terminal, press Return, and wait for it to finish before the next one.

## The weights the app loads

`src/scripts/download.py --app` fetches them from their sources into `weights/` and checks each SHA-256; the Dockerfile
runs it while the image is built, so no weights go into git.

| File | Size | Where it comes from | Licence | A public server may use it? |
| --- | ---: | --- | --- | --- |
| RTMPose-m body7, `end2end.onnx` (pose) | 54 MB (a 51 MB zip) | download.openmmlab.com (OpenMMLab's ONNX export) | **none stated for the weights**; MMPose's code is Apache-2.0; 4 of its 7 training sets are research-only | **unclear** (above) |
| RF-DETR Small, `rf-detr-small.pth` (players) | 386 MB | repo.roboflow.com | Apache-2.0 (Nano to Large) | yes |
| OpenCLIP ViT-B/32 LAION-2B (shot types) | 605 MB | huggingface.co/laion/CLIP-ViT-B-32-laion2B-s34B-b79K | MIT | yes |
| WASB tennis, `wasb_tennis_best.pth.tar` (ball) | 6 MB | Google Drive, from WASB-SBDT's model zoo | MIT (the repository's; no separate weights licence) | yes |
| TransNetV2 (camera cuts) | 31 MB | inside the transnetv2-pytorch 1.0.5 package on PyPI | MIT | yes |

**Ways to solve the pose question:** (1) decide that a free, non-commercial demo with credit is within "this
non-commercial case study" (SOURCES.md's reading), and say so on the page; (2) ask OpenMMLab (an issue on
github.com/open-mmlab/mmpose) whether the body7 weights may be used in a free public demo; (3) use a pose model
whose weights have a stated licence: that changes the pipeline's results, so it would be a new version, scored
again, not the frozen one.

## 1. A Modal account, and this Mac connected to it (once)

Make a free account at https://modal.com (sign in with GitHub is easiest; the free plan includes $30 of compute a
month). Then, in Terminal:

```
~/.venvs/padel-cv/bin/python -m venv ~/.venvs/modal && ~/.venvs/modal/bin/pip install modal && ~/.venvs/modal/bin/modal setup
```

A browser window opens: click "Authorize". Terminal then says the token was saved.

Modal prints a warning that Python 3.10 is end-of-life and that its version 1.7.0 will not support it: only a
warning. The Modal client the app was checked with (1.6.4) runs on 3.10, and pip on 3.10 installs the newest
client that still does. The image itself runs Python 3.10.19 (the pipeline's).

## 2. Deploy

```
cd ~/Computer_vision_test && ~/.venvs/modal/bin/modal deploy src/deploy/modal_app.py
```

The first deploy builds the image (Python packages, ffmpeg, and about 1.1 GB of weights fetched from their
sources): 10 to 20 minutes. Later deploys reuse what did not change. At the end it prints a list of the app's
functions; the line for `web` ends with a link like
`https://<your-workspace>--padel-ai-referee-web.modal.run`. **That is the app's link.** (It is also on
https://modal.com/apps, under padel-ai-referee, then `web`.)

If the build stops while fetching `wasb_tennis_best.pth.tar`: Google Drive sometimes refuses downloads of a popular
file for a while. Wait an hour and run the same command again.

## 3. Check it, and put the link on the demo page

```
~/.venvs/padel-cv/bin/python src/scripts/go_live.py https://<your-workspace>--padel-ai-referee-web.modal.run
```

(Paste your own link from step 2.) It checks the live app from this Mac: the home page (with its YouTube box) and two
samples, a 61 s upload refused, another site's link refused, then the 22.8 s cut of dev 80 uploaded through the page and followed to its results (up to 30
minutes; it prints each stage as it goes: the first run also waits for the GPU container to start). It prints each
stage's time beside this Mac's, the cost of the run, and an estimate for a 60 s clip. Only if every check passes
does it put the link on the demo page (src/demo/app.js and the README), export dist/site/ again (the old one is kept
beside it), check that page, and commit. Its last lines say whether YouTube answers the hosted app ("YouTube from the
hosted app: works" or "YouTube refused the hosted app: <reason>"; this never stops it: uploads work either way) and
then `Live: <link>` or `Not live yet: <what failed>`; the details are in docs/go_live_report.md.

To run the checks without changing anything, add `--dry-run` at the end.

## 4. Upload the demo page again

Upload the new `dist/site/` folder to Cloudflare Pages as before (your project, "Create deployment", drag the
folder in), so the demo page's "Try it on your own clip" line links to the app.

Then, once the deck is exported as a PDF, put the page's link and the deck in the repo (it checks both links,
commits, and never pushes; add `--dry-run` to see what it would do first):

```
~/.venvs/padel-cv/bin/python src/scripts/final_links.py --page https://<your-project>.pages.dev --deck <the deck.pdf>
```

## 5. After a change to the app

Run step 2's command again. The link stays the same.

## 6. When the review is over, stop it

```
~/.venvs/modal/bin/modal app stop padel-ai-referee
```

The uploads' Volume (`padel-ai-referee-runs`) stays until you delete it in Modal's dashboard (its Storage page, or
`~/.venvs/modal/bin/modal volume delete padel-ai-referee-runs`); while the app runs, every run on it is deleted 24
hours after it ended.

## What it costs, and how to watch it

Modal's dashboard (https://modal.com, signed in) shows each app's containers and the month's usage and cost under
your workspace's settings. docs/DEPLOY.md has the details: what a 60 s clip costs, how to change the GPU, and two
other hosts.
