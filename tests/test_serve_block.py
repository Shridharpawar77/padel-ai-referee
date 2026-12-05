"""Session K2's serve block (padel.viz.serve_block): lines from the serve's own calls, "not seen" never guessed."""

from padel.io.event_log import Call, Event, RallyLog
from padel.viz.serve_block import before_first_tag, serve_block, server_bounce_row

FPS = 30.0
START = 1000          # the clip's first source frame
THRESHOLD = 0.90


def serve_log(calls: list[Call]) -> RallyLog:
    """A rally log whose serve, by the far-left slot, is at source frame 1100 (clip frame 100)."""
    serve = Event("r_serve", "serve", 1100, 1100 / FPS, p=0.5, calls=calls, player_slot="far_left")
    return RallyLog({"calibration": "fitted on dev"}, "r1", 20, 1100, 1500, 1100 / FPS, 1500 / FPS, [serve])


def checks(bounce_frame: int | None = 1087) -> list[Call]:
    """The serve's calls as eval 20's log has them: behind the line both, the waist abstaining, the box unseen."""
    bounce_evidence = {"court_m": [3.1, 18.4]} | ({"frame": bounce_frame} if bounce_frame else {})
    return [Call("below_waist", "abstain", 0.37, 0.27),
            Call("bounce_behind_line", "abstain", 0.9999, 0.43, bounce_evidence),
            Call("server_behind_line", "yes", 1.0, 0.95),
            Call("lands_in_box", "abstain", 0.5, 0.0, {"seen": False, "no_call": True}, "no call: serve bounce not seen"),
            Call("serve", "abstain", 0.5, 0.0, {"no_call": True}, "no call: not seen: lands in box")]


def test_the_block_lists_who_the_bounce_and_each_check_against_the_threshold():
    block = serve_block([serve_log(checks())], START, FPS, {"far_left": "team_A_right"}, THRESHOLD)
    texts = [line["text"] for line in block["lines"]]
    assert block["frame"] == 100
    assert texts[0] == "Server: team_A_right, far side"
    assert texts[1] == "Server's bounce at 2.90 s (frame 87), behind the line: p 1.00, no call (0.43 < 0.90)"
    assert texts[2] == "Server behind the line: p 1.00, called YES (0.95 >= 0.90)"
    assert texts[3] == "Hit below the waist: p 0.37, no call (0.27 < 0.90)"
    assert texts[4] == "Lands in the box: not seen"       # a check nobody saw is never given a p
    assert [line["called"] for line in block["lines"]] == [False, False, True, False, False]
    assert block["verdict"]["text"] == "Verdict (calls version 1.1): no call (not seen: lands in box)"


def test_a_bounce_without_a_frame_is_not_seen_and_gets_no_row():
    logs = [serve_log(checks(bounce_frame=None))]
    assert serve_block(logs, START, FPS, {}, THRESHOLD)["lines"][1]["text"] == "Server's bounce: not seen"
    assert server_bounce_row(logs, START, FPS, {}, THRESHOLD) is None


def test_the_server_bounce_row_sits_at_its_evidence_frame_before_the_log_starts():
    row = server_bounce_row([serve_log(checks())], START, FPS, {87: [820.4, 318.9]}, THRESHOLD)
    assert (row["frame"], row["source_frame"], row["event"], row["kind"]) == (87, 1087, "server_bounce", "serve")
    assert row["position_px"] == [820.4, 318.9] and row["court_m"] == [3.1, 18.4]
    assert row["badge"] == "Server's bounce · behind the line, p 1.00"
    assert row["calls"][0]["kind"] == "bounce_behind_line"


def test_no_serve_no_block():
    log = serve_log([])
    log.events = []
    assert serve_block([log], START, FPS, {}, THRESHOLD) is None
    assert server_bounce_row([log], START, FPS, {}, THRESHOLD) is None


def test_the_line_before_the_first_tag():
    rows = [{"frame": 30, "badge": None}, {"frame": 87, "badge": "Server's bounce", "tag": "shown"},
            {"frame": 100, "badge": "Serve", "tag": "shown"}]
    assert before_first_tag("shot_080", rows, FPS) == {"until": 87, "text": "Before the serve: players getting ready"}
    assert before_first_tag("shot_020", rows, FPS)["text"] == \
        "Not logged before 2.90 s: the previous point, then the ball passed to the server"
    assert before_first_tag("not_a_demo_clip", rows, FPS) is None
