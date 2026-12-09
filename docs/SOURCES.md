# Sources

Every video, dataset, repository, weight file and package this project uses,
with its link and licence. Add an entry before using anything new.

Last updated 2026-12-02 (session E1: huggingface_hub used directly by src/scripts/download.py, the footage question resolved by the brief, the Kuwait 2026 window; session C3: FIP ball size and mass, the tennis-ball drag coefficient; session C2: FIP enclosure dimensions, pypdf, Node.js test use, ffmpeg review clips). Licences were checked against each project's own
LICENSE file or package metadata on that date.

## Footage

| What | Link | Licence | How we use it |
|---|---|---|---|
| Premier Padel Rotterdam 2026, women's final highlights (beIN SPORTS USA, 15:29) | https://www.youtube.com/watch?v=MO6ZyevAtdU | Standard YouTube licence. All rights reserved by the rights holders (beIN SPORTS, Premier Padel). | Downloaded by `src/scripts/download_data.py` to `data/raw/` (gitignored) for non-commercial research and evaluation in this case study. Never committed or redistributed. Format 270 + 140-7: 1920x1080 H.264 at 29.97 fps, original English AAC audio. |

| Premier Padel Kuwait 2026, men's final highlights, "Coello/Tapia vs Tello/Arce" (beIN SPORTS USA, 9:58), the window 60-240 s only | https://www.youtube.com/watch?v=FqOTXaY-i_w | Standard YouTube licence. All rights reserved by the rights holders (beIN SPORTS, Premier Padel). | Another match, never tuned on (session E's item 9). The window was fixed before anyone looked at it. Downloaded 2026-12-02 by `src/scripts/download.py --kuwait` (yt-dlp format 137: 1080p H.264, 29.97 fps, no audio) to `data/external/kuwait_2026/` (gitignored), then rewritten losslessly to the 5,395 frames it shows. Run through the frozen pipeline for the demo only; the page credits it with this link. Not committed or redistributed beyond the demo clips. |

| "The Best POINTS in All of Padel HISTORY" (TOP PADEL, 7:26, 2024): a compilation; used for its Premier Padel Madrid P1 point (Lebron/Galan against Chingotto/Tello, about 1:07 to 2:09) and its 2:10 to 2:40 (a Brussels P2 rally on a grey court, a World Padel Tour rally) | https://www.youtube.com/watch?v=A9ABYEeOxOs | Standard YouTube licence. All rights reserved by the rights holders (Premier Padel, World Padel Tour and the channel). | Session N, 2026-12-07: a test of the web app on other venues (the court fit's fallback), after the app refused it. Parts fetched with the local app's own yt-dlp call (`padel.app_rules.youtube_args`: 1080p, no audio, no cookies or account) to `data/madrid/` (gitignored) and run through `src/scripts/run_clip.py`. Not shown on the demo page, never committed or redistributed; QA stills under `src/demo/qa/n/` are not committed either. |

The client who set the assignment supplied the Rotterdam clip, so the live page may
show it with overlays (CLAUDE.md, "Footage rights"); the page says it was
supplied for this assignment. Any other footage needs its own entry here.

## Datasets

| What | Link | Licence | How we use it |
|---|---|---|---|
| PadelTracker100 v2 (Zenodo record 17020011) | https://zenodo.org/records/17020011 (concept: https://zenodo.org/records/14653706) | CC BY 4.0 | Labels, scripts and notebook downloaded to `data/external/padeltracker100/` (gitignored). Planned for fine-tuning the ball tracker. Its labels index the authors' own edited 30 fps exports, which were not published. Those exports were cut from two World Padel Tour broadcasts on YouTube, both private as of 2026-12-01: women's final https://www.youtube.com/watch?v=tCuZ6i-aVbY ("Final 🚺 Estrella Damm Barcelona Master Final 2022", identified from a Wayback Machine snapshot of 2024-02-04) and men's final https://www.youtube.com/watch?v=Mdq42o4jdg0 (by elimination). See `docs/data_audit_padeltracker100.md`. Its `scripts.zip` contains YOLO training scripts, which we do not run (project rule: no Ultralytics or YOLO). |

CC BY 4.0 requires attribution:

> Bada-Nerín, R., Rodríguez, P., Kreibel, D., Teodoro Rodríguez, J. V.,
> Pedrayes, O. D., Usamentiaga, R., Fontenla-Seco, Y., Ben Lestón, P.,
> Rodríguez Trillo, S., Lozano García, N., & Mosquera Bonasorte, F. (2025).
> PadelTracker100: A Dataset for Intelligent Player and Ball Tracking in Padel
> Sports (v2) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.17020011

The dataset paper, read for how the frames were made: Bada-Nerín et al.,
"PadelTracker100: A dataset for intelligent player and ball tracking in padel
sports", Data in Brief 65 (2026) 112546,
https://doi.org/10.1016/j.dib.2026.112546.

## Code repositories (git submodules in `src/third_party/`)

| What | Link | Pinned commit | Licence |
|---|---|---|---|
| TrackNetV3 | https://github.com/qaz812345/TrackNetV3 | `6eda442` (2026-09-03) | MIT. GitHub's licence detector shows "NOASSERTION", but the LICENSE file is the MIT text, and the README says the MIT licence covers both the code and the pretrained checkpoints. |
| WASB-SBDT | https://github.com/nttcom/WASB-SBDT | `923462c` (2023-11-23) | MIT |

## Pretrained weights (in `weights/`, gitignored; fetched by `src/scripts/download_weights.sh`)

| File | Source | Trained on | Licence | SHA-256 |
|---|---|---|---|---|
| `tracknetv3/TrackNet_best.pt` | `TrackNetV3_ckpts.zip`, Google Drive id `1CfzE87a0f6LhBp0kniSl1-89zaLCZ8cA` (TrackNetV3 README) | Shuttlecock Trajectory Dataset (badminton) | MIT (TrackNetV3 README) | `df867641a02712b021f04548ff4b1208ddfdb47f629ab2094ceb978667e83b1a` |
| `tracknetv3/InpaintNet_best.pt` | same zip | same | MIT | `5749b66b8002f3ad9e0af841604004706fc796df30599e6bf01952696009688c` |
| `transnetv2-pytorch-weights.pth` (inside the transnetv2-pytorch 1.0.5 wheel, not in `weights/`) | PyPI `transnetv2-pytorch==1.0.5`; converted from the official TransNetV2 TensorFlow SavedModel (https://github.com/soCzech/TransNetV2, `inference/transnetv2-weights`) | TransNetV2 training set (ClipShots + TRECVID IACC.3 synthetic transitions) | MIT | `a313d0b3bebfa9a71914b375bfdf918a30b5c3b1e6be51972d35dd8078b442de` |
| `open_clip/.../open_clip_model.safetensors` (Hugging Face cache under `weights/open_clip/`, downloaded by open_clip on first use) | https://huggingface.co/laion/CLIP-ViT-B-32-laion2B-s34B-b79K (open_clip tag `ViT-B-32` / `laion2b_s34b_b79k`) | LAION-2B (English subset) | MIT (Hugging Face model card) | `ac4f8c4b88af6d963118cbf40ad93176d092abbedfcb752601ae1866352656e6` |
| `rfdetr/rf-detr-small.pth` | https://repo.roboflow.com/rfdetr/small_coco/checkpoint_best_regular.pth (rfdetr 1.12.1 `RF_DETR_SMALL` asset, MD5 `fb37061c1af7bace359c91b723a8d5c1`), downloaded by rfdetr on first use | COCO 2017 | Apache-2.0 (RF-DETR Nano to Large) | `d81979a9213a2109345158ce9232668df4c1ae52e9b8db3f2ec0a8cbad959b33` |
| `rtmpose/.../rtmpose-m_simcc-body7_pt-body7_420e-256x192-e48f03d0_20230504/end2end.onnx` | https://download.openmmlab.com/mmpose/v1/projects/rtmposev1/onnx_sdk/rtmpose-m_simcc-body7_pt-body7_420e-256x192-e48f03d0_20230504.zip (the file rtmlib 0.0.16 uses for RTMPose-m body) | Body7: AI Challenger, MS COCO, CrowdPose, MPII, sub-JHMDB, Halpe, PoseTrack18 (RTMPose README) | No licence is stated for the weights; MMPose's repository licence is Apache-2.0 (checked 2026-12-02). Several Body7 datasets (AI Challenger, MPII, PoseTrack18, sub-JHMDB) have research-only terms, so we treat the weights as fit for this non-commercial case study only. | `5c0a4bf67953e6d2ac43ce15e77dc9d5d354ae18430a47d2c5963a7bc5683e3c` |
| `wasb/wasb_tennis_best.pth.tar` | Google Drive id `14AeyIOCQ2UaQmbZLNQJa1H_eSwxUXk7z` (WASB-SBDT MODEL_ZOO.md) | TrackNet tennis dataset (Huang et al., 2019) | MIT (repo licence; MODEL_ZOO.md states no separate licence for the weights) | `9d391239ab10c733f8e5bfadf16ab72838e7a8ebc88e8ae2038501c03d42b4bb` |

## Python packages (`requirements.txt`)

| Package | Version | Licence |
|---|---|---|
| torch | 2.14.1 | BSD-3-Clause for PyTorch itself; bundled parts add Apache-2.0 (some WITH LLVM-exception), BSD-2-Clause, BSL-1.0 and MIT |
| torchvision | 0.29.2 | BSD-3-Clause |
| opencv-python | 5.1.0.95 | Apache-2.0 |
| opencv-contrib-python (pulled in by rtmlib) | 5.1.0.95 | Apache-2.0 |
| numpy | 2.2.6 | BSD-3-Clause |
| pandas | 2.3.3 | BSD-3-Clause |
| yt-dlp | 2026.10.21 | Unlicense |
| yt-dlp-ejs | 0.8.0 | Unlicense AND MIT AND ISC |
| rfdetr | 1.12.1 | Apache-2.0 (code, and the Nano to Large weights only; XL and 2XL weights use a different licence and must not be used) |
| supervision | 0.32.3 | MIT |
| onnxruntime | 1.23.2 | MIT |
| rtmlib | 0.0.16 | Apache-2.0 |
| matplotlib | 3.10.9 | Matplotlib licence (PSF-based, BSD-compatible) |
| tqdm | 4.70.1 | MPL-2.0 AND MIT |
| gdown | 6.5.2 | MIT |
| parse | 1.22.4 | MIT |
| pycocotools | 2.0.11 | BSD-2-Clause |
| pyyaml | 6.0.4 | MIT |
| pytest | 9.2.0 | MIT |
| trackers (Roboflow; ByteTrack moved here from supervision) | 2.6.1 | Apache-2.0 |
| pyDeprecate (pulled in by rfdetr and trackers; rfdetr needs <0.10) | 0.9.0 | MIT |
| transnetv2-pytorch (PyTorch port of TransNetV2, with weights converted from the official TensorFlow checkpoint) | 1.0.5 | MIT (Copyright (c) 2020 Tomáš Souček, the original TransNetV2 author; package by allenday, https://github.com/allenday/transnetv2_pytorch) |
| ffmpeg-python (required by transnetv2-pytorch) | 0.2.0 | Apache-2.0 |
| open_clip_torch | 4.2.2 | MIT |
| timm (pulled in by open_clip_torch) | 1.0.31 | Apache-2.0 |
| scikit-learn | 1.7.2 | BSD-3-Clause |
| scipy | 1.15.3 | BSD-3-Clause |
| scenedetect (PySceneDetect; fallback shot detector, not used unless TransNetV2 fails) | 0.7.3 | BSD-3-Clause |
| av (PyAV; fallback decoder, not used by default) | 17.1.0 | BSD-3-Clause |
| setuptools (build backend for the editable install of `src/padel`) | >=64 | MIT |
| huggingface_hub (pulled in by open_clip_torch; `src/scripts/download.py` calls it directly to fetch the CLIP weights into `weights/open_clip/`) | 2.5.0 | Apache-2.0 |

## Reference documents

| What | Link | Licence | How we use it |
|---|---|---|---|
| FIP Rules of Padel | https://www.padelfip.com/wp-content/uploads/2025/12/FIP_Rules-of-Padel.pdf | All rights reserved (FIP) | Read only, as the reference for serve rules, lets and the mesh rule where the brief is silent (session B's rules engine), and (2026-12-02, session C2) for the enclosure and net dimensions in `src/configs/court.yaml` ("Enclosure": back walls 3 m wall + 1 m fence; side walls Variant 1, stepped; "The net": 0.88 m centre, 0.92 m ends). Not redistributed. |
| LTA "Rules of Padel" (FIP's Regulations of the Padel Game, revision 1 January 2017) | https://www.lta.org.uk/490bb5/siteassets/compete/padel/file/rules-of-padel.pdf | All rights reserved (FIP / LTA) | Read only (2026-12-08, session S): the rule numbers that `src/padel/events/calls_v1_3.py` cites for the point call (12, 13(b), (e), (f), (h), (i), (j), 15(a), 13(c)). Its text was read from the PDF's compressed streams with a few lines of zlib (`data/scratch_s/pdf_text.py`, not committed). Not redistributed. |
| FIP Ball Certification Process (and FIP padel ball approval documents) | https://www.padelfip.com/wp-content/uploads/2025/12/FIP_Ball_Certification_Process_EN_GB_actualizado.pdf | All rights reserved (FIP) | Read only (2026-12-02, session C3): the ball's diameter (6.35 to 6.77 cm) and mass (56.0 to 59.4 g), whose midpoints set the air-drag constant in `src/padel/ball/flight.py`. The figures were read from a web search of the FIP documents, not from the PDF itself; the FIP rules and approval documents give the same ranges. |
| Cross, R. and Lindsey, C. (2014), "Measurements of drag and lift on tennis balls in flight", Sports Engineering 17(2), 89-96, doi:10.1007/s12283-013-0144-9 | https://link.springer.com/article/10.1007/s12283-013-0144-9 | Journal article (cited, not redistributed) | Read only (2026-12-02, session C3), via its abstract: tennis balls in flight have a drag coefficient of 0.507 +- 0.024, independent of speed and spin. Our felt padel ball uses the brief's 0.55 (`src/padel/ball/flight.py`), between this and higher wind-tunnel values. |

## Fonts (bundled with the pages, no CDN)

| What | Link | Licence | How we use it |
|---|---|---|---|
| Inter (variable, Latin subset: `inter-latin-wght.woff2`) | https://github.com/rsms/inter, file from the npm package `@fontsource-variable/inter` 5.3.1 (https://www.npmjs.com/package/@fontsource-variable/inter) | SIL Open Font License 1.1 (Copyright 2016 The Inter Project Authors); the licence is beside the font as `Inter-OFL.txt` | Session O, 2026-12-08: the body text of the demo page (`src/demo/fonts/`) and the web app's pages (`src/upload/fonts/`, a copy: the app serves only `src/upload/` on its home page). |
| Space Grotesk (variable, Latin subset: `space-grotesk-latin-wght.woff2`) | https://github.com/floriankarsten/space-grotesk, file from the npm package `@fontsource-variable/space-grotesk` 5.3.1 (https://www.npmjs.com/package/@fontsource-variable/space-grotesk) | SIL Open Font License 1.1 (Copyright 2020 The Space Grotesk Project Authors); the licence is beside the font as `SpaceGrotesk-OFL.txt` | Session O: headings and big numbers on the same pages. |

## Command-line tools

| Tool | Licence | Used for |
|---|---|---|
| ffmpeg / ffprobe (Homebrew build) | GPL-3.0+ for this build (built with --enable-gpl --enable-version3) | Merging the download, probing it, cutting the smoke clip; scaling frames for TransNetV2; generating the demo page's placeholder test video (`-f lavfi -i testsrc`, not committed); cutting the review page's 720p clips and checking their frame times with ffprobe (`padel.review.media`, 2026-12-02); piping QA videos to libx264 (`padel.io.h264`) |
| Node.js | MIT | JavaScript runtime that yt-dlp needs for YouTube; since 2026-12-02 also runs `node --check` and the review page's key-by-key test (`src/tests/js/review_flow.js`, skipped without node). Not needed to run the page. |
| pypdf 5.1.0 (Python) | BSD-3-Clause | Installed into a scratch folder (`data/tmp_c2/pylib`, not the venv, not in requirements.txt) once, only to extract the text of the FIP rules PDF on 2026-12-02. Not a project dependency. |

## Checked but not used yet

| What | Link | Licence | Note |
|---|---|---|---|
