"""scripts/second_look_report.py: which added bounces fall outside their rally's labelled span."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "second_look_report.py"
spec = importlib.util.spec_from_file_location("second_look_report", SCRIPT)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def test_outside_span_lists_bounces_before_the_start_and_from_the_end_on():
    rallies = {7: {"start_frame": 100, "end_frame": 200}}
    answers = {"rally:7": {"added": [{"frame": 98, "type": "floor", "in_out": "out"},
                                     {"frame": 150, "type": "glass"},
                                     {"frame": 200, "type": "net"}]},
               "rally:9": {"added": [{"frame": 1, "type": "floor"}]},          # not a labelled rally
               "shot:7": {"class": "live"}}
    rows = report.outside_span(answers, rallies)
    assert [(r["frame"], r["where"]) for r in rows] == [(98, "before the serve hit (rally start)"),
                                                       (200, "at or after the rally end")]


def test_count_table_counts_each_half_per_surface():
    rows = [{"split": "eval", "type": "floor", "half": "near"}, {"split": "eval", "type": "floor", "half": "far"},
            {"split": "eval", "type": "net", "half": "net"}]
    table = report.count_table(rows)
    assert "| eval | floor | 1 | 1 | 0 | 0 | 2 |" in table
    assert "| eval | all | 1 | 1 | 1 | 0 | 3 |" in table
