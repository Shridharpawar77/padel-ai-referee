# The web app's image (session M): one recipe for every host. Modal builds it with modal.Image.from_dockerfile
# (src/deploy/modal_app.py); Render and a Hugging Face Space build it as it is.
# Build context: this repo folder, on a computer that has dist/site/ (the 8 samples: src/scripts/export_site.py) and the
# src/third_party/ submodules (git clone --recurse-submodules). .dockerignore keeps footage, weights and QA images out.
# Kept to what Modal's Dockerfile builder supports (modal.com/docs/guide/existing-images): no EXPOSE, HEALTHCHECK,
# LABEL or VOLUME, no ${VAR:-default} in ENV, python and pip on the PATH (the python image's). Modal ignores USER
# and runs as root. Never built on the Mac it was written on (no Docker there): docs/DEPLOY.md says what was tested.
FROM python:3.10.19-slim-trixie

# ffmpeg and ffprobe: the upload check, the lossless rewrite, the page's clips and the overlay video.
# libgl1 and libglib2.0-0: OpenCV's desktop build needs them (rtmlib, trackers and scenedetect require that build).
# nodejs: yt-dlp runs YouTube's JavaScript with it (--js-runtimes node, as on the Mac; session O: YouTube links in
# hosted mode). Debian trixie's package is Node 20, which yt-dlp's EJS supports.
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg libgl1 libglib2.0-0 nodejs \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements-app.txt .
RUN pip install --no-cache-dir -r requirements-app.txt

# The weights, fetched from their sources at build time and checked against their SHA-256 (never in git): about
# 1.1 GB (docs/GO_LIVE.md has the table, with each licence).
COPY src/scripts/download.py src/scripts/download.py
RUN python src/scripts/download.py --app

COPY . .
# The pipeline reads its weights from /app/weights only, so nothing is fetched from the Hugging Face Hub at run time.
ENV PYTHONPATH=/app/src PORT=7860 HF_HUB_OFFLINE=1
# A Hugging Face Space runs the container as user 1000 (Modal and Render as root): the run folders must be writable.
RUN mkdir -p /app/data/uploads && chmod -R a+rwX /app/data

# Hosted mode: uploads and YouTube links (60 s per clip or part; uploads 300 MB), one job at a time with 5 waiting,
# 3 jobs per address per hour, 2 hours of processing per UTC day, everything deleted 24 hours after its job ends. The app listens on $PORT
# (Render sets it; a Space uses 7860). On Modal this command is not used: src/deploy/modal_app.py starts the app itself.
CMD ["python", "src/scripts/app.py", "--mode", "hosted"]
