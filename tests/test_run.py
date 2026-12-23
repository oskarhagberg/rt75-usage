import fcntl
import time
from dataclasses import replace
from datetime import datetime, timezone

import pytest

import run
from keyboard import KeyboardError
from run import ConfigError, State, load_interval, should_send
from usage import Bar, View

T0 = 1_800_000_000.0
RESET = int(T0) + 9000
VIEW = View("2h", Bar(40, "green", "18:20", RESET), Bar(60, "green", "Fri 06:00", RESET + 86400))


def session(**changes):
    return replace(VIEW, session=replace(VIEW.session, **changes))


def sent(view=VIEW, **changes):
    return replace(State(view=view, sent_at=T0, attempt_at=T0), **changes)


def test_first_run_sends():
    assert should_send(VIEW, State(), T0)


def test_unchanged_view_is_never_resent():
    assert not should_send(VIEW, sent(), T0 + 86400)


@pytest.mark.parametrize("change", [{"percent": 41}, {"colour": "yellow"}])
def test_ordinary_change_waits_ten_minutes(change):
    assert not should_send(session(**change), sent(), T0 + 599)
    assert should_send(session(**change), sent(), T0 + 600)


def test_interval_can_be_changed():
    assert not should_send(session(percent=41), sent(), T0 + 1799, 1800)
    assert should_send(session(percent=41), sent(), T0 + 1800, 1800)


def test_turning_red_does_not_wait_for_the_interval():
    assert not should_send(session(colour="red"), sent(), T0 + 299)
    assert should_send(session(colour="red"), sent(), T0 + 300)


def test_second_red_in_the_same_window_waits():
    state = sent(session(colour="orange"), red_sent={"session": RESET})
    assert not should_send(session(colour="red"), state, T0 + 300)
    assert should_send(session(colour="red", reset_at=RESET + 18000), state, T0 + 300)


@pytest.mark.parametrize("reset_at", [RESET + 18000, None])
def test_limit_reset_does_not_wait_for_the_interval(reset_at):
    state = sent(sent_at=RESET - 240.0)
    assert not should_send(session(percent=0, reset_at=reset_at), state, RESET + 59)
    assert should_send(session(percent=0, reset_at=reset_at), state, RESET + 60)


def test_a_drop_before_the_reset_is_an_ordinary_change():
    other_account = session(percent=5, reset_at=RESET + 3600)
    assert not should_send(other_account, sent(), T0 + 599)
    assert should_send(other_account, sent(), T0 + 600)


@pytest.mark.parametrize("failures, wait", [(1, 300), (2, 600), (3, 1200), (4, 2400), (5, 3600), (500, 3600)])
def test_retries_back_off(failures, wait):
    state = sent(failures=failures)
    assert not should_send(session(colour="red"), state, T0 + wait - 1)
    assert should_send(VIEW, state, T0 + wait)


def test_not_updated_is_sent_only_after_several_runs():
    old = replace(VIEW, corner="not updated")
    assert not should_send(old, sent(stale_runs=4), T0 + 86400)
    assert should_send(old, sent(stale_runs=5), T0 + 86400)


def test_clock_set_back_does_not_block_updates():
    assert should_send(session(percent=41), sent(), T0 - 86400)


def test_state_survives_saving(tmp_path):
    state = sent(red_sent={"session": RESET, "week": None}, failures=2, stale_runs=3)
    state.save(tmp_path / "state.json")
    assert State.load(tmp_path / "state.json") == state


@pytest.mark.parametrize("text", ["", "{", "[]", '{"view": 3}', '{"sent_at": "x"}'])
def test_damaged_state_counts_as_none(tmp_path, text):
    (tmp_path / "state.json").write_text(text)
    assert State.load(tmp_path / "state.json") == State()


@pytest.mark.parametrize("text, seconds", [("", 600), ("interval_minutes = 10", 600), ("interval_minutes = 5", 300)])
def test_interval_from_config(tmp_path, text, seconds):
    (tmp_path / "config.toml").write_text(text)
    assert load_interval(tmp_path / "config.toml") == seconds
    assert load_interval(tmp_path / "missing.toml") == 600


@pytest.mark.parametrize("value", ["4", '"x"', "true", "nan", "= ="])
def test_bad_config_is_refused(tmp_path, value):
    (tmp_path / "config.toml").write_text(f"interval_minutes = {value}")
    with pytest.raises(ConfigError):
        load_interval(tmp_path / "config.toml")


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / ".claude").mkdir()
    write_usage(tmp_path, 40)
    return tmp_path


def write_usage(home, percent):
    reset = datetime.fromtimestamp(time.time() + 9000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    (home / ".claude/.statusline-usage-cache").write_text(
        f"UTILIZATION={percent}\nRESETS_AT={reset}\nTIMESTAMP={int(time.time())}\n"
    )


@pytest.fixture
def uploads(monkeypatch):
    done = []
    monkeypatch.setattr(run.keyboard, "find", lambda: b"path")
    monkeypatch.setattr(run.keyboard, "upload", lambda pixels, open_device: done.append(pixels))
    return done


def folder(home):
    return home / ".local/state/rt75-usage"


def log(home):
    return (folder(home) / "log").read_text()


def test_sends_once_then_stays_quiet(home, uploads):
    assert run.main([]) == 0
    assert run.main([]) == 0
    assert len(uploads) == 1
    state = State.load(folder(home) / "state.json")
    assert state.view.session.percent == 40 and state.failures == 0


def test_missing_keyboard_is_not_an_attempt(home, uploads, monkeypatch):
    monkeypatch.setattr(run.keyboard, "find", lambda: None)
    assert run.main([]) == 0
    assert uploads == [] and State.load(folder(home) / "state.json") == State()


def test_no_upload_when_the_attempt_cannot_be_saved(home, uploads, monkeypatch):
    def full(self, path):
        raise OSError("disk full")

    monkeypatch.setattr(State, "save", full)
    assert run.main([]) == 1
    assert uploads == []


def test_attempt_is_saved_before_the_upload(home, uploads, monkeypatch):
    seen = []
    monkeypatch.setattr(
        run.keyboard, "upload", lambda pixels, open_device: seen.append(State.load(folder(home) / "state.json"))
    )
    run.main([])
    assert seen[0].failures == 1 and seen[0].attempt_at > 0


def test_failed_upload_is_logged_and_waits(home, uploads, monkeypatch):
    calls = []

    def unplugged(pixels, open_device):
        calls.append(1)
        raise KeyboardError("lost the keyboard")

    monkeypatch.setattr(run.keyboard, "upload", unplugged)
    assert run.main([]) == 1
    assert run.main([]) == 0
    assert len(calls) == 1
    assert log(home).count("lost the keyboard") == 1


def test_red_upload_is_remembered(home, uploads):
    write_usage(home, 95)
    run.main([])
    state = State.load(folder(home) / "state.json")
    assert state.red_sent == {"session": state.view.session.reset_at}


def test_only_one_run_at_a_time(home, uploads):
    folder(home).mkdir(parents=True)
    with open(folder(home) / "lock", "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        assert run.main([]) == 0
    assert uploads == []


def test_bad_config_stops_uploads_and_is_logged_once(home, uploads):
    (home / ".config/rt75-usage").mkdir(parents=True)
    (home / ".config/rt75-usage/config.toml").write_text("interval_minutes = 1")
    assert run.main([]) == 1
    assert run.main([]) == 1
    assert uploads == []
    assert log(home).count("interval_minutes") == 1


def test_missing_usage_file_uploads_nothing(home, uploads):
    (home / ".claude/.statusline-usage-cache").unlink()
    assert run.main([]) == 0
    assert uploads == []


def test_force_resends_but_not_within_five_minutes(home, uploads):
    run.main([])
    assert run.main(["--force"]) == 0
    assert len(uploads) == 1
    path = folder(home) / "state.json"
    state = State.load(path)
    replace(state, sent_at=state.sent_at - 300, attempt_at=state.attempt_at - 300).save(path)
    run.main(["--force"])
    assert len(uploads) == 2


def test_preview_only_draws(home, uploads, tmp_path):
    assert run.main(["--preview", str(tmp_path / "p.png")]) == 0
    assert (tmp_path / "p.png").exists() and uploads == []


def make_usage_old(home):
    path = home / ".claude/.statusline-usage-cache"
    path.write_text(path.read_text().replace(f"TIMESTAMP={int(time.time())}", f"TIMESTAMP={int(time.time()) - 7200}"))


def test_waking_up_with_an_old_file_waits_for_the_app(home, uploads):
    make_usage_old(home)
    for _ in range(4):
        run.main([])
    assert uploads == []
    write_usage(home, 41)
    run.main([])
    assert len(uploads) == 1
    assert State.load(folder(home) / "state.json").stale_runs == 0


def test_file_that_stays_old_is_shown_once(home, uploads):
    make_usage_old(home)
    for _ in range(12):
        run.main([])
    assert len(uploads) == 1


def test_every_failure_is_logged_with_the_next_try(home, uploads, monkeypatch):
    def unplugged(pixels, open_device):
        raise KeyboardError("lost the keyboard")

    monkeypatch.setattr(run.keyboard, "upload", unplugged)
    path = folder(home) / "state.json"
    run.main([])
    state = State.load(path)
    replace(state, attempt_at=state.attempt_at - 300).save(path)
    run.main([])
    assert "next try in 5 minutes" in log(home)
    assert "next try in 10 minutes" in log(home)


def test_failing_to_save_after_an_upload_is_logged(home, uploads, monkeypatch):
    save, calls = State.save, []

    def second_fails(self, path):
        calls.append(1)
        if len(calls) == 2:
            raise OSError("disk full")
        save(self, path)

    monkeypatch.setattr(State, "save", second_fails)
    assert run.main([]) == 1
    assert "disk full" in log(home)
    assert State.load(folder(home) / "state.json").failures == 1


def test_every_upload_is_logged(home, uploads):
    run.main([])
    path = folder(home) / "state.json"
    replace(State.load(path), attempt_at=0.0).save(path)
    run.main(["--force"])
    assert log(home).count("sent: session 40%") == 2
