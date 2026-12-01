# Fine-tuning TrackNetV3 on our own labelled frames

How TrackNetV3's training code expects its data, and what it takes to
fine-tune the badminton weights on our dev frames. Read from the pinned
submodule commit `6eda442` (`third_party/TrackNetV3`) on 2026-12-01:
`train.py`, `dataset.py`, `preprocess.py`, `test.py`, `predict.py` and
`utils/general.py`. Nothing has been trained.

**In short:** TrackNetV3 trains on folders of PNG frames, one CSV of ball
centres per rally, and one background median per rally. Every frame in a
rally needs a label row. Fine-tuning from the pretrained weights needs a
two-change patch to `train.py`
(`third_party/patches/tracknetv3_init_weights.patch`). Training runs only on
a CUDA GPU.

## Folder layout

`dataset.py` sets `data_dir = 'data'`, a path relative to the **current
working directory**, and `train.py` never overrides it. So training must run
from a folder that contains `data/`. `train.py` itself can live elsewhere: it
imports its sibling modules from its own folder.

```
<work dir>/
  data/
    train/
      match1/                     # must be "match" + an integer (sorted by it)
        csv/
          <rally>_ball.csv        # one per rally
        frame/
          <rally>/
            0.png 1.png ...       # every frame of the rally, numbered from 0
            median.npz            # background median of this rally
      match2/ ...
    val/
      match1/ ...                 # same layout; required, train.py always builds it
```

- A rally is the unit of a training sequence. For us, one rally folder is one
  labelled stretch inside one live-play shot, so a cut never falls inside a
  rally.
- `preprocess.py` builds `frame/` from `video/<rally>.mp4`. It also moves each
  match's last rally into `val/` and copies the badminton dataset's corrected
  test labels. We should not run it. Our own prepare step writes `frame/`,
  `csv/` and `median.npz` directly, and `video/` is then not needed (the
  dataset only lists `frame/` folders).
- The dataset caches `data/img_config_288x512_<split>.npz` and
  `data/data_l8_s1_heatmap_<split>.npz` on first use. Delete them whenever the
  data changes, or training silently uses the old index.

## CSV format

`<rally>_ball.csv`, comma-separated, one row per frame, header
`Frame,Visibility,X,Y`.

| Column | Meaning |
|---|---|
| `Frame` | Frame number inside the rally, 0-based; `<Frame>.png` must exist |
| `Visibility` | 1 if the ball is visible, else 0 |
| `X`, `Y` | Ball centre in pixels **of the saved frame**, not of 512×288 |

Rules that follow from the code:

- **"No ball" is X = 0 and Y = 0.** The training target is built from X and Y
  alone (`_get_heatmap` returns an empty map when `cx == cy == 0`), and the
  evaluation derives visibility from that map. `Visibility` is not used for
  the target. A not-visible row must have X = Y = 0, not the last known
  position. Empty cells are filled with 0.
- **Every frame needs a row.** Training windows are 8 consecutive CSV rows. A
  missing frame would silently join frames that are not neighbours in time.
- `0.png` must exist in every rally folder: its size sets the scale between
  the saved frame and 512×288.

## Input size, sequence length and target

| Setting | Value | Where |
|---|---|---|
| Input size | 512 × 288 (width × height) | `HEIGHT`, `WIDTH` in `utils/general.py` |
| Resize | PIL `Image.resize` default (bicubic) from the saved frame, at load time | `dataset.py` `__getitem__` |
| Sequence length | 8 frames in, 8 heatmaps out | `--seq_len 8` (pretrained value) |
| Background mode | `concat`: the median image is put in front of the 8 frames, so 27 input channels (9 × RGB) | `--bg_mode concat` (pretrained value) |
| Pixel scaling | divide by 255 | `dataset.py` |
| Target | a filled disc of radius 2.5 px at 512×288 (`SIGMA`), not a Gaussian | `_get_heatmap` |
| Train windows | every start frame (`sliding_step=1`) | `train.py` |
| Val windows | non-overlapping (`sliding_step=seq_len`) | `train.py` |
| Frame format | PNG only (`IMG_FORMAT = 'png'`) | `utils/general.py` |

Frames can be saved at 1920×1080, as upstream does, or already resized to
512×288 with PIL's default resize. Both give the same model input, because
PIL returns an unchanged copy when asked to resize to the image's own size.
512×288 has about 14 times fewer pixels. If we resize ourselves, X and Y in the CSV must be in 512×288
pixels too.

## Background median

- **Training:** `preprocess.py` takes the per-pixel median of every frame of a
  rally video, converts BGR to RGB, and saves it as float `median.npz` (key
  `median`; lossless on purpose). It also writes a match-level median, the
  median of the rally medians. At load time the dataset uses
  `match<N>/median.npz` if it exists, otherwise `frame/<rally>/median.npz`.
- **For us:** CLAUDE.md requires a median per shot, never across a cut. So we
  write **no** match-level `median.npz`. Each rally folder gets the median of
  **all frames of its shot**, not only the labelled stretch. A short stretch
  contains a ball and players that barely move, and they would leak into a
  median taken over it alone. The median must be RGB and the same size as the
  saved frames.
- **Inference:** `predict.py` takes the median over every frame of the video it
  is given, or over at most `--max_sample_num` frames of `--video_range` with
  `--large_video`. So to keep the per-shot rule at inference, give it a clip
  that is exactly one shot.

## Validation and checkpoint choice

- `train.py` evaluates on `data/val/` after every epoch. It saves
  `<save_dir>/TrackNet_best.pt` when validation accuracy is **at least** the
  best so far, and `TrackNet_cur.pt` every epoch.
- Accuracy is (TP + TN) / all frames, from `test.py`'s `evaluate`:
  - TP: a predicted ball within `--tolerance` (default 4 px at 512×288, which
    is 15 px at 1080p) of a visible label.
  - FP1: a predicted ball further than that.
  - FP2: a ball predicted on a not-visible frame.
  - FN: no ball predicted on a visible frame.
  - TN: no ball predicted on a not-visible frame.
  - A predicted heatmap is thresholded at 0.5, and the centre of its largest
    blob is the ball.
- **The val split must come from dev blocks too.** Picking the best epoch is
  tuning, so `labels/eval/` can never be the val split (CLAUDE.md). Hold out
  one or more dev stretches, ideally from a different dev block than the
  training stretches.

## Starting from the pretrained badminton weights

`weights/tracknetv3/TrackNet_best.pt` was saved at epoch 18 with
`seq_len 8`, `bg_mode concat`, `alpha 0.5` (mixup), Adam, learning rate 0.001,
batch size 10, seed 13. Loaded into `get_model('TrackNet', 8, 'concat')` on
CPU, all keys match.

`train.py` has no option to start from pretrained weights. `--resume_training`
is not a substitute:

- It reads `<save_dir>/TrackNet_cur.pt` and then `ckpt['max_val_acc']`. The
  released checkpoint has no such key (its keys are `epoch`, `model`,
  `optimizer`, `param_dict`), so it raises `KeyError`.
- Even with that key it would restore the badminton optimizer state, continue
  from epoch 19 and replace our arguments with the checkpoint's `param_dict`.

Resuming our own runs is broken as well. With torch 2.14, `torch.load` refuses
`TrackNet_cur.pt` with `UnpicklingError`. The checkpoint stores
`max_val_acc` as a NumPy float, which torch ≥ 2.6 will not unpickle with its
default `weights_only=True`. Checked on 2026-12-01 with a checkpoint built the
way `train.py` builds one. Colab disconnects make resume essential.

### The patch

`third_party/patches/tracknetv3_init_weights.patch` makes two changes to
`train.py`, and nothing else:

1. A new `--init_weights PATH` argument. On a fresh run (not a resume) it loads
   `ckpt['model']` from PATH into the model before training. The optimizer,
   epoch counter and best-accuracy record start fresh.
2. The resume `torch.load` gets `weights_only=False`. This is safe because the
   file is our own checkpoint.

The patch lives in our repo and the submodule stays at its pinned commit.
Apply it in the working copy before training, for example on Colab after
cloning:

```
git -C third_party/TrackNetV3 apply ../patches/tracknetv3_init_weights.patch
```

`git apply --check` passes against `6eda442`, and the patched file compiles.

### Commands

From the work folder that holds `data/`:

```
# New fine-tuning run
python <repo>/third_party/TrackNetV3/train.py \
  --model_name TrackNet --seq_len 8 --bg_mode concat --alpha 0.5 \
  --init_weights <repo>/weights/tracknetv3/TrackNet_best.pt \
  --learning_rate 1e-4 --batch_size 10 --epochs 10 \
  --save_dir <drive>/tracknetv3_ft --verbose

# Resume after a disconnect (reads <save_dir>/TrackNet_cur.pt)
python <repo>/third_party/TrackNetV3/train.py \
  --model_name TrackNet --epochs 10 --save_dir <drive>/tracknetv3_ft \
  --resume_training --verbose
```

- `--seq_len 8 --bg_mode concat` are required. They fix the first layer's
  27 input channels, and other values will not load the pretrained weights.
- `--alpha 0.5` keeps the mixup the weights were trained with.
- `--learning_rate 1e-4` and `--epochs 10` are untested starting points, not
  tuned values. The rate is ten times below the from-scratch rate, so that the
  first updates do not wipe out the pretrained features.
- On resume, `train.py` restores every argument except `--epochs` and
  `--verbose` from the checkpoint.

## Other gotchas

- **GPU only.** `train.py` calls `.cuda()` directly. There is no CPU smoke test
  of training. (`predict.py` at this commit already picks CUDA, MPS or CPU.)
- **"test" in a rally path changes the label file.** `dataset.py` reads
  `corrected_csv/` instead of `csv/` whenever the string `test` appears in a
  rally folder path. Paths are relative (`data/train/...`), so only our own
  match and rally names matter. Never use "test" in them.
- `num_workers` equals the batch size, up to 16. That is fine on Linux. On
  macOS spawned workers copy the data (see LIMITATIONS.md).
- `train_tracknet` reads the global `train_loader`, not its argument. It works
  when run as a script, but not if imported.
- **InpaintNet stays pretrained.** It is trained separately, on TrackNet's own
  predictions (`generate_mask_data.py`), and we are not changing it now.

## What this means for our labels

- **Training needs every frame of a stretch labelled.** The bake-off labels
  (every 3rd frame) are enough to score models but not to train TrackNetV3
  as they are. Filling the gaps by linear interpolation is possible, but wrong
  at hits, bounces and wall contacts, where the path bends between labelled
  frames. If we fine-tune, label every frame of the training stretches, or
  interpolate only between labels with no contact in between, and say so.
- **One rally folder per stretch.** It needs a `median.npz` computed over the
  whole shot, frames named `0.png` upwards, and X = Y = 0 on not-visible rows.
- **Train and val stretches come only from dev blocks** (`split_for_frame`),
  with val from a different dev block than train where possible.
