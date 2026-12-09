# Putting the AI referee online

The web app (`src/scripts/app.py --mode hosted`) in one Docker image (the repo's `Dockerfile`), on **Modal** (a GPU per
job: your choice, and the one `src/scripts/go_live.py` checks), or on **Render** or a **Hugging Face Space** (CPUs
only). Every host runs the same code: uploads (60 s and 300 MB per clip) and YouTube video links (session O: a part
of up to 60 s, or the whole video if it is that short), one job at a time with at most 5 waiting, 3 jobs per address
per hour (uploads and links together), 2 hours of processing per UTC day across everyone, and every upload and result
deleted 24 hours after its job ends. YouTube often blocks downloads from cloud servers: `src/scripts/go_live.py` says in
one line whether it answers the hosted app; when it does not, the page says why and suggests uploading the part.

Written on 7 Dec 2026 (session M) without an account anywhere: **nothing here has been deployed, and the image has
never been built** (no Docker on the Mac it was written on). "What was tested" at the end says what was checked.
**Read the licence question at the top of docs/GO_LIVE.md before deploying anywhere** (decided on 7 Dec: a free,
non-commercial demo, credited on its pages).

## How long a 60 s clip takes

| Where | 20 s clip | 60 s clip | How it was found |
| --- | ---: | ---: | --- |
| This Mac (M4, GPU stages on MPS) | 152 s | 505 s (8.4 min) | measured (docs/final_report_M.md, item 1) |
| This Mac, everything on the CPU | 217 s | about 12 min | 20 s measured (`PADEL_DEVICE=cpu`); 60 s estimated below |
| Modal: an L4 GPU and 8 CPU cores | | about 6 to 9 min, plus about a minute to start | estimated below; `go_live.py` measures it |
| Hugging Face Space, free "CPU basic" (2 vCPU) | | about 45 to 70 min | estimated below |
| Hugging Face Space, "CPU upgrade" (8 vCPU) | | about 20 min | estimated below |
| Render "Pro" (2 CPU, 4 GB) | | about an hour | as the free Space: the same CPU count |

How these were estimated, from item 1's timings on this Mac (60 s clip, MPS): the two GPU stages (players 140 s,
ball 57 s) are 39% of the time; pose on the CPU (in "players_assign", 204 s) is 40%; the rest (shots, court,
flights, the page's clips) about 21%. On the 20 s clip forced onto the CPU, the players stage took 53 s against
50 s and the ball stage 70 s against 16 s; slowing the 60 s run's two GPU stages the same way gives about 700 s on
the M4's 10 cores. **Modal:** an L4 should run the two GPU stages 2 to 5 times faster than the M4's GPU (about 1
minute instead of 3.3); the CPU stages, pose above all, stay on CPU cores, which on a server are about as fast as
the M4's or up to 1.5 times slower (5 to 7.5 minutes instead of 5.1); the container's start and the models' loading
add about a minute. **CPU-only hosts:** the stages use every core they get; 2 vCPUs (about one physical core) should
be 4 to 6 times slower than the M4's 10 cores, 8 vCPUs 1.5 to 2 times. These are estimates from core counts, not
measurements on those machines; `src/scripts/go_live.py` prints Modal's real stage times beside the Mac's.

The whole-rally fit runs after the results open (up to 15 minutes per rally, 4 chains at once): it does not delay
the results page. On a CPU-only host it shares the CPUs with the next job.

## Modal (your choice: an L4 per job, nothing to pay while idle)

**What runs where** (`src/deploy/modal_app.py`): a small web container (1 core, 2 GiB) serves the pages and sleeps
after 5 minutes without a visitor (the next visit waits a few seconds while it starts); each job runs on its own
L4 container (8 cores, 16 GiB), one at a time, at most 30 minutes; the whole-rally fit runs afterwards on a CPU
container (4 cores, 8 GiB); an hourly function deletes runs 24 hours after they ended. Uploads and results live on
a Modal Volume, `padel-ai-referee-runs`.

**Cost** (modal.com/pricing, 7 Dec 2026, billed by the second): an L4 $0.000206 a second ($0.74 an hour), a CPU core
$0.0000131 a second, memory $0.00000222 per GiB a second. The job container (L4, 8 cores, 16 GiB) costs $0.000347 a
second ($1.25 an hour): **a 60 s clip's job, about 7 minutes, is about $0.15**; its fit (4 cores, 8 GiB, at most 15
minutes per rally) at most $0.06 per rally; the web container (1 core, 2 GiB) about $0.06 an hour while someone is
on the page, and nothing while it sleeps. The daily cap (2 hours of processing) holds the GPU's bill under about
$2.50 a day. The free Starter plan includes $30 of compute a month: about 140 one-minute clips with their fits.

**Deploy** (the first time: docs/GO_LIVE.md, steps 1 and 2):

```
cd ~/Computer_vision_test && ~/.venvs/modal/bin/modal deploy src/deploy/modal_app.py
```

The first build takes 10 to 20 minutes (packages, ffmpeg, about 1.1 GB of weights). The command prints the link
of the `web` function, ending in `.modal.run`: the app's shareable link.

**Redeploy after a change:** the same command. Modal rebuilds only the layers that changed (a change to the code
rebuilds the last layer only: a minute or two). The link stays the same.

**See the usage and the costs:** sign in at https://modal.com: the app's page (Apps, padel-ai-referee) lists its
containers, their logs and each call; your workspace's settings show the month's usage and bill. A budget limit can
be set there too.

**Change the GPU:** in `src/deploy/modal_app.py`, the line `GPU = "L4"`: for example `"T4"` (cheaper and slower) or
`"A10G"`, `"L40S"` (faster). Then deploy again. `GPU_CPUS`, `GPU_MEMORY_MB`, `JOB_LIMIT_S` and `WEB_IDLE_S` are
beside it.

**Stop the app:**

```
~/.venvs/modal/bin/modal app stop padel-ai-referee
```

Stopping ends every container and the link stops answering; the Volume stays until you delete it (Modal's
dashboard, Storage, or `~/.venvs/modal/bin/modal volume delete padel-ai-referee-runs`). Deploying again starts it.

## Alternative 1: a Hugging Face Space (free, CPU only, slow)

**Cost:** the free "CPU basic" hardware (2 vCPU, 16 GB) costs nothing and sleeps after 48 hours without visitors;
"CPU upgrade" (8 vCPU, 32 GB) is about $0.03 an hour; GPU hardware starts at about $0.40 an hour (prices as found by
a web search on 7 Dec 2026: check https://huggingface.co/pricing). On the free hardware a 60 s clip takes about an
hour, so the daily cap (2 hours) allows about two clips a day.

**Steps:**

1. Make an account at https://huggingface.co.
2. Create a new Space (https://huggingface.co/new-space): a name, SDK "Docker", template "Blank", hardware "CPU
   basic", public. Click "Create Space".
3. The Space is a git repository: its page shows the command to clone it. Clone it next to this repo, copy this
   repo's files into it (not data/, weights/ or .git/; with dist/site/ and the src/third_party/ submodules' files), then
   in that folder: `git lfs install`, `git lfs track "*.mp4"` (dist/site/ holds 92 MB of video, and the Hub wants
   files over 10 MB in Git LFS), `git add .`, `git commit -m "padel referee"`, `git push`.
4. The Space builds the Dockerfile (20 to 40 minutes) and starts the app on port 7860. Its link,
   `https://huggingface.co/spaces/<you>/<name>`, is the shareable one.

## Alternative 2: Render (an always-on server, CPU only)

**Cost:** the model stages need 3 to 4 GB of memory, so the free and Starter instances are too small; "Pro" (2 CPU,
4 GB) is about $85 a month, "Pro Plus" (4 CPU, 8 GB) about $175 a month (as found on 7 Dec 2026: check
https://render.com/pricing). A 60 s clip on Pro takes about as long as on the free Space.

**Steps:**

1. Push this repo to GitHub with dist/site/ in it (it is gitignored here: add it on a separate deploy branch) and
   with its submodules.
2. Make an account at https://render.com and connect GitHub.
3. "New", "Web Service", pick the repo: Render finds the Dockerfile. Pick the "Pro" instance type, then "Create Web
   Service".
4. Render sets $PORT, which the app listens on. Its link ends in `.onrender.com`.

## What was tested, and what was not

See docs/final_report_M.md, item 3, for the details.

- **Tested on this Mac:** the app in hosted mode on port 8010 (in session M without the YouTube box, which session
  O added with a 60 s limit and tested on this Mac with the Madrid link: docs/final_report_O.md; a 61 s upload refused before
  anything ran, a second upload waiting its turn, a fourth from one address refused, the daily cap's refusal with
  the samples still opening); `src/deploy/modal_app.py` imported with a stand-in for the `modal` package in a bare
  Python (nothing but `modal` needed), with what it asks Modal for checked (src/tests/test_modal_app.py); the job's
  body (`src/deploy/modal_jobs.job_body`) called as a plain Python function on a 22.8 s clip in a folder laid out like
  the image (only what .dockerignore lets in, only the app's weights, `HF_HUB_OFFLINE=1` and an empty Hugging Face
  cache), then the fit's body and the clean-up's; `src/scripts/download.py --app` alone in an empty folder, as the
  image's build step runs it: the four weights fetched from their sources, SHA-256 matching (it first failed: the
  Google Drive download did not make its folder; fixed); the Linux packages resolved by pip (a dry run for Linux
  x86_64 and Python 3.10, wheels only); src/scripts/go_live.py against the hosted mode on this Mac (`--dry-run`).
- **Not tested:** anything on Modal or another host (no account); the Docker image (no Docker on this Mac); a CUDA
  GPU (the detectors still check the GPU against the CPU on 10 frames before trusting it, as on the Mac's MPS);
  Google Drive refusing a download on the build machine (it can, for a while, when a file is popular: run the
  build again later); Modal's error when a Volume reload meets an open file (the app then answers from the view
  it has); the client address Modal's proxy passes (go_live.py checks it on the live app).
