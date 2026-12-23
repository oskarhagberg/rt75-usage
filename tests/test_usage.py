from datetime import datetime

import pytest

from usage import SESSION, WEEK, load_view, pace_colour


def at(text):
    return datetime.fromisoformat(text).timestamp()


NOW = at("2026-12-23T13:14:00Z")


@pytest.fixture
def cache(tmp_path):
    def write(**changes):
        values = {
            "UTILIZATION": "20",
            "RESETS_AT": "2026-12-23T17:20:00Z",
            "TIMESTAMP": str(int(NOW)),
            "WEEKLY_UTILIZATION": "69",
            "WEEKLY_RESETS_AT": "2026-12-25T05:00:00Z",
        }
        values.update(changes)
        path = tmp_path / "cache"
        path.write_text("".join(f"{k}={v}\n" for k, v in values.items() if v is not None))
        return path

    return write


@pytest.mark.parametrize("percent, colour", [(37, "green"), (38, "yellow"), (45, "orange"), (50, "red")])
def test_colour_follows_projected_usage(percent, colour):
    assert pace_colour(percent, NOW + SESSION / 2, SESSION, NOW) == colour


def test_week_uses_its_own_window():
    assert pace_colour(69, NOW + WEEK * (1 - 0.763), WEEK, NOW) == "orange"


@pytest.mark.parametrize("percent, colour", [(20, "green"), (90, "red")])
def test_first_minutes_of_a_window_are_not_projected(percent, colour):
    assert pace_colour(percent, NOW + SESSION - 539, SESSION, NOW) == colour


@pytest.mark.parametrize("percent, colour", [(50, "green"), (95, "red")])
def test_colour_without_a_known_reset(percent, colour):
    assert pace_colour(percent, None, SESSION, NOW) == colour


def test_labels_are_local_time(cache):
    view = load_view(cache(), NOW)
    assert view.session.percent == 20
    assert view.session.reset_label == "resets 18:20"
    assert view.week.percent == 69
    assert view.week.reset_label == "resets Fri 06:00"


@pytest.mark.parametrize(
    "reset, corner",
    [("2026-12-23T17:20:00Z", "4h"), ("2026-12-23T14:13:00Z", "<1h"), ("", "")],
)
def test_corner_shows_whole_hours_left(cache, reset, corner):
    assert load_view(cache(RESETS_AT=reset), NOW).corner == corner


def test_passed_session_reset_shows_an_empty_session(cache):
    view = load_view(cache(UTILIZATION="80", RESETS_AT="2026-12-23T13:13:00Z"), NOW)
    assert (view.session.percent, view.session.colour, view.session.reset_label) == (0, "green", "resets -")
    assert view.session.reset_at is None
    assert view.corner == ""


def test_old_file_is_marked(cache):
    assert load_view(cache(), NOW + 3600).corner == "3h"
    assert load_view(cache(), NOW + 3601).corner == "not updated"


def test_old_file_gives_the_same_view_as_time_passes(cache):
    path = cache(UTILIZATION="60")
    assert load_view(path, NOW + 2 * 3600) == load_view(path, NOW + 5 * 3600)


def test_missing_week_keeps_the_session(cache):
    view = load_view(cache(WEEKLY_UTILIZATION=None, WEEKLY_RESETS_AT=None), NOW)
    assert view.week is None
    assert view.session.percent == 20


@pytest.mark.parametrize("value", ["abc", "", "nan"])
def test_unreadable_percentage_gives_no_view(cache, value):
    assert load_view(cache(UTILIZATION=value), NOW) is None


def test_missing_or_empty_file_gives_no_view(tmp_path):
    assert load_view(tmp_path / "nothing", NOW) is None
    (tmp_path / "empty").write_text("")
    assert load_view(tmp_path / "empty", NOW) is None


def test_reset_time_jitter_does_not_change_the_view(cache):
    a = load_view(cache(RESETS_AT="2026-12-23T17:19:59.6Z"), NOW)
    b = load_view(cache(RESETS_AT="2026-12-23T17:20:00Z"), NOW)
    assert a == b
