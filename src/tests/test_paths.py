"""padel.paths (session W): the repo's folders, and old paths written before the move mapped to where they are now."""

from padel import paths


def test_the_root_is_the_repo_and_every_tracked_folder_is_there():
    assert (paths.ROOT / "README.md").exists() and (paths.ROOT / "pyproject.toml").exists()
    for folder in (paths.SRC, paths.DOCS, paths.CONFIGS, paths.SCRIPTS, paths.DEMO, paths.UPLOAD, paths.REVIEW,
                   paths.DEPLOY, paths.TESTS, paths.THIRD_PARTY, paths.LABELS, paths.OUTPUTS):
        assert folder.is_dir(), folder
    assert (paths.CONFIGS / "court.yaml").exists() and (paths.LABELS / "eval" / "rallies.json").exists()
    assert (paths.OUTPUTS / "v1_0" / "rallies").is_dir()


def test_old_paths_map_to_where_they_are_now():
    assert paths.moved("results/rallies/shot_007.json") == "docs/outputs/v1_0/rallies/shot_007.json"
    assert paths.moved("results_v1_1/rallies/shot_020.json") == "docs/outputs/v1_1/rallies/shot_020.json"
    assert paths.moved("labels/dev/rallies.json") == "docs/labels/dev/rallies.json"
    assert paths.moved("configs/court.yaml") == "src/configs/court.yaml"
    assert paths.moved("scripts/app.py") == "src/scripts/app.py"


def test_other_paths_are_unchanged():
    for path in ("data/raw/MO6ZyevAtdU.mp4", "docs/results/eval.md", "src/padel/paths.py", "weights/wasb/x.pth.tar",
                 "results_v1_2/x.json", "labelsx/y.json"):
        assert paths.moved(path) == path


def test_every_old_folder_maps_to_one_that_exists():
    for new in paths.MOVED.values():
        assert (paths.ROOT / new).is_dir(), new
