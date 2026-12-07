"""padel.app_rules (session M): the upload checks, the YouTube arguments, the queue, the rate limit and the
clean-up rule of the web app, without a server."""

import pytest

from padel import app_rules as rules


def facts(duration_s=20.0, fps=30000 / 1001, width=1920, height=1080, size=40_000_000):
    return {"duration_s": duration_s, "fps": fps, "width": width, "height": height, "bytes": size}


def test_a_broadcast_clip_within_the_limits_is_accepted():
    assert rules.refusal(facts(), rules.HOSTED) is None
    assert rules.refusal(facts(duration_s=600, size=2_000_000_000), rules.LOCAL) is None   # 10 minutes on this Mac
    assert rules.refusal(facts(fps=60.0, width=1280, height=720), rules.HOSTED) is None    # rewritten to 1080p29.97


@pytest.mark.parametrize("bad, mode, words", [
    ({}, rules.HOSTED, "not a video"),
    (facts(duration_s=61), rules.HOSTED, "61 seconds long; the limit here is 60 seconds"),
    (facts(duration_s=601), rules.LOCAL, "10.0 minutes long; the limit here is 10 minutes"),
    (facts(size=301_000_000), rules.HOSTED, "301 MB; the limit here is 300 MB"),
    (facts(fps=25.0), rules.HOSTED, "25.00 fps"),
    (facts(width=1440, height=1080), rules.HOSTED, "16:9")])
def test_what_is_refused_and_why_in_plain_words(bad, mode, words):
    assert words in rules.refusal(bad, mode)


def test_only_a_known_suffix_is_kept_from_the_file_name():
    assert rules.upload_suffix("My Rally (final).MOV") == ".mov"
    assert rules.upload_suffix("../../etc/passwd.mp4") == ".mp4"
    assert rules.upload_suffix("clip.avi") is None and rules.upload_suffix("clip") is None
    assert rules.upload_suffix("x.mp4; rm -rf") is None


def test_job_ids_are_random_and_safe():
    ids = {rules.new_job_id() for _ in range(100)}
    assert len(ids) == 100 and all(rules.JOB_ID.fullmatch(i) and len(i) == 16 for i in ids)
    assert not rules.JOB_ID.fullmatch("../etc") and not rules.JOB_ID.fullmatch("a/b")


@pytest.mark.parametrize("start, end, expected", [("1:00", "1:20", (60.0, 80.0)), ("75", "0:01:30", (75.0, 90.0)),
                                                  ("0:00", "10:00", (0.0, 600.0))])
def test_the_youtube_part_is_read_from_minutes_and_seconds(start, end, expected):
    assert rules.youtube_section(start, end, rules.LOCAL) == expected


@pytest.mark.parametrize("start, end, words", [("1:20", "1:00", "after the start"), ("0:00", "10:01", "limit here is 10"),
                                               ("one", "1:00", "minutes:seconds"), ("1:00", "", "minutes:seconds")])
def test_a_bad_youtube_part_is_refused(start, end, words):
    assert words in rules.youtube_section(start, end, rules.LOCAL)


@pytest.mark.parametrize("start, end", [("2.10", "2.40"), ("1:05", "2.09"), ("75.5", "90")])
def test_a_dot_is_never_read_as_a_decimal_point(start, end):
    # Session N: "2.10" to "2.40" was read as 2.1 to 2.4 seconds and fetched a third of a second.
    assert "with a colon, for example 2:10 and 2:40" in rules.youtube_section(start, end, rules.LOCAL)
    assert rules.youtube_section("2:10", "2:40", rules.LOCAL) == (130.0, 160.0)


def test_a_part_shorter_than_the_pages_shortest_clip_is_refused():
    assert "is 3 seconds long" in rules.youtube_section("1:00", "1:03", rules.LOCAL)
    assert rules.youtube_section("1:00", "1:06", rules.LOCAL) == (60.0, 66.0)


def test_the_youtube_download_is_an_argument_list_for_that_part_only(tmp_path):
    url = "https://www.youtube.com/watch?v=MO6ZyevAtdU"
    args = rules.youtube_args(url, 60.0, 80.0, tmp_path / "source_link.mp4")
    assert isinstance(args, list) and all(isinstance(a, str) for a in args)
    assert args[args.index("--download-sections") + 1] == "*60.00-80.00"
    assert args[-2:] == ["--", url]                 # the link comes after "--": it can never be read as an option
    assert "--cookies" not in args and "--proxy" not in args and "--cookies-from-browser" not in args


@pytest.mark.parametrize("url, ok", [("https://www.youtube.com/watch?v=MO6ZyevAtdU", True), ("http://a.b/c", True),
                                     ("file:///etc/passwd", False), ("-o /tmp/x", False),
                                     ("https://a.b/c d", False), ("https://a.b/\"><script>", False)])
def test_only_a_plain_web_link_is_taken(url, ok):
    assert rules.is_web_link(url) is ok


def queued(job_id, at, address="k1", **more):
    """A run's state as the app writes it when a job is accepted."""
    return {"id": job_id, "state": "queued", "queued_at": at, "address": address, **more}


def test_the_queue_runs_first_in_first_out_and_holds_at_most_five():
    states = [queued(f"job{k}", 100.0 - k) for k in range(5)]      # job4 came first
    assert rules.waiting(states) == ["job4", "job3", "job2", "job1", "job0"]
    assert rules.queue_full(states, rules.HOSTED) and not rules.queue_full(states[:4], rules.HOSTED)
    assert rules.queue_position(states, "job4") == 1 and rules.queue_position(states, "job0") == 5
    states[0]["state"] = "running"                                  # job0 left the queue
    states[2]["state"] = "cancelled"                                # job2 was cancelled while it waited
    assert rules.waiting(states) == ["job4", "job3", "job1"] and rules.queue_position(states, "job0") is None
    assert not rules.queue_full(states * 3, rules.LOCAL)            # no limit on this Mac


def test_one_address_starts_at_most_three_jobs_an_hour():
    t0 = 1000.0
    states = [queued(f"job{k}", t0 + k, state="done") for k in range(3)]   # ended or not, each one counts
    assert rules.rate_limited(states, "k1", t0 + 60, rules.HOSTED)          # a fourth within the hour
    assert not rules.rate_limited(states, "k2", t0 + 60, rules.HOSTED)      # another address is not affected
    assert not rules.rate_limited(states, "k1", t0 + rules.RATE_WINDOW_S + 1, rules.HOSTED)   # an hour on
    assert not rules.rate_limited(states * 4, "k1", t0 + 60, rules.LOCAL)  # no limit on this Mac


def test_the_address_key_is_a_salted_hash_not_the_address():
    key = rules.address_key("1.2.3.4", b"salt one")
    assert len(key) == 16 and "1.2.3.4" not in key
    assert key == rules.address_key("1.2.3.4", b"salt one") != rules.address_key("1.2.3.5", b"salt one")
    assert key != rules.address_key("1.2.3.4", b"salt two")


def test_the_daily_cap_counts_each_jobs_time_inside_todays_utc_day():
    day = rules.utc_day_start(1_765_000_000.0)
    assert day % 86400 == 0 and day <= 1_765_000_000.0 < day + 86400
    now = day + 10 * 3600
    states = [{"id": "a", "started": day - 600, "ended": day + 600},     # 10 of its 20 minutes fall today
              {"id": "b", "started": day + 3600, "ended": day + 3600 + 1800},
              {"id": "c", "started": now - 300},                          # still running: counts until now
              {"id": "d", "state": "queued"}]                             # not started: nothing yet
    assert rules.processing_today(states, now) == pytest.approx(600 + 1800 + 300)
    assert not rules.over_daily_cap(states, now, rules.HOSTED)
    states.append({"id": "e", "started": day + 7200, "ended": day + 7200 + 5000})
    assert rules.over_daily_cap(states, now, rules.HOSTED)                 # 2 hours reached
    assert not rules.over_daily_cap(states, now, rules.LOCAL)              # no cap on this Mac
    assert not rules.over_daily_cap(states, day + 86400 + 60, rules.HOSTED)   # a new UTC day


def test_the_address_is_the_one_the_hosts_proxy_added():
    assert rules.client_address("10.0.0.1", None) == "10.0.0.1"
    assert rules.client_address("10.0.0.1", "6.6.6.6, 1.2.3.4") == "1.2.3.4"   # the first entry is the client's word


def test_runs_are_deleted_24_hours_after_their_job_ends():
    hour = 3600
    assert rules.expired({"ended": 0}, 24 * hour + 1, 24) and not rules.expired({"ended": 0}, 23 * hour, 24)
    assert not rules.expired({"state": "running", "created": 0}, 47 * hour, 24)   # a job still going is kept
    assert rules.expired({"state": "running", "created": 0}, 49 * hour, 24)       # unless it was cut off long ago
    assert not rules.expired({"ended": 0}, 100 * hour, None)              # this Mac keeps its runs
