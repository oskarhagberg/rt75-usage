"""Sends the current Claude usage to the keyboard, if it is worth a write to its flash memory.

Started every minute by launchd. Each upload wears the keyboard's flash, so every doubt here is
settled by not sending.
"""

import argparse
import fcntl
import json
import math
import os
import sys
import time
import tomllib
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

import keyboard
from picture import encode, render
from usage import Bar, View, load_view

DEFAULT_MINUTES = 10
MINIMUM_MINUTES = 5
RETRY_AFTER = 300


class ConfigError(Exception):
    pass


def load_interval(path: Path) -> int:
    """Seconds between ordinary updates."""
    try:
        minutes = tomllib.loads(path.read_text()).get("interval_minutes", DEFAULT_MINUTES)
    except FileNotFoundError:
        minutes = DEFAULT_MINUTES
    except (OSError, ValueError) as error:
        raise ConfigError(f"cannot read {path}: {error}") from error
    if isinstance(minutes, bool) or not isinstance(minutes, int | float) or not math.isfinite(minutes):
        raise ConfigError("interval_minutes must be a number")
    if minutes < MINIMUM_MINUTES:
        raise ConfigError(f"interval_minutes must be at least {MINIMUM_MINUTES}, to spare the keyboard's memory")
    return round(minutes * 60)


@dataclass(frozen=True)
class State:
    view: View | None = None  # what the keyboard shows
    sent_at: float = 0.0
    attempt_at: float = 0.0
    failed: bool = False
    red_sent: dict[str, int | None] = field(default_factory=dict)  # bar -> the reset it turned red before

    @classmethod
    def load(cls, path: Path) -> "State":
        try:
            data = json.loads(path.read_text())
            view = data["view"]
            if view is not None:
                bars = {name: Bar(**view[name]) if view[name] else None for name in ("session", "week")}
                view = View(view["corner"], **bars)
            return cls(
                view, float(data["sent_at"]), float(data["attempt_at"]), bool(data["failed"]), dict(data["red_sent"])
            )
        except (OSError, ValueError, KeyError, TypeError):
            return cls()

    def save(self, path: Path) -> None:
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(asdict(self)))
        os.replace(temporary, path)


def _since(then: float, now: float) -> float:
    return now - then if now >= then else math.inf  # the clock was set back


def _is_urgent(name: str, old: Bar | None, new: Bar | None, state: State) -> bool:
    if old is None or new is None:
        return False
    was_reset = new.percent < old.percent and new.reset_at != old.reset_at
    already_sent = name in state.red_sent and state.red_sent[name] == new.reset_at
    turned_red = new.colour == "red" and old.colour != "red" and not already_sent
    return was_reset or turned_red


def should_send(view: View, state: State, now: float, interval: int = DEFAULT_MINUTES * 60) -> bool:
    if state.failed:
        return _since(state.attempt_at, now) >= RETRY_AFTER
    if state.view is None:
        return True
    if view == state.view:
        return False
    if _since(state.sent_at, now) >= interval:
        return True
    return _is_urgent("session", state.view.session, view.session, state) or _is_urgent(
        "week", state.view.week, view.week, state
    )


def _log(folder: Path, message: str) -> None:
    """Appends to the log, unless it would only repeat the last line."""
    print(message)
    path = folder / "log"
    try:
        lines = path.read_text().splitlines() if path.exists() else []
        if not lines or not lines[-1].endswith(f"  {message}"):
            with path.open("a") as file:
                file.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {message}\n")
    except OSError:
        pass


def _update(folder: Path, force: bool) -> int:
    now = time.time()
    try:
        interval = load_interval(Path.home() / ".config/rt75-usage/config.toml")
    except ConfigError as error:
        _log(folder, f"error: {error}")
        return 1
    view = load_view(Path.home() / ".claude/.statusline-usage-cache", now)
    if view is None:
        _log(folder, "no usage to show: is the Claude Usage app running?")
        return 0
    state = State.load(folder / "state.json")
    forced = force and _since(state.attempt_at, now) >= RETRY_AFTER
    if not forced and not should_send(view, state, now, interval):
        return 0
    path = keyboard.find()
    if path is None:
        return 0

    pixels = encode(render(view))
    # Recorded as failed until it has succeeded. If this can't be saved, sending would
    # repeat every minute, so don't send.
    attempt = replace(state, attempt_at=now, failed=True)
    try:
        attempt.save(folder / "state.json")
    except OSError as error:
        _log(folder, f"error: cannot save state, so nothing was sent: {error}")
        return 1
    try:
        keyboard.upload(pixels, lambda: keyboard.open_path(path))
    except keyboard.KeyboardError as error:
        _log(folder, f"error: {error}")
        return 1
    red = {name: bar.reset_at for name, bar in (("session", view.session), ("week", view.week)) if bar and bar.colour == "red"}
    State(view, now, now, False, {**state.red_sent, **red}).save(folder / "state.json")
    week = f"{view.week.percent}%" if view.week else "-"
    _log(folder, f"sent: session {view.session.percent}%, week {week}, corner '{view.corner}'")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="rt75-usage", description=__doc__.splitlines()[0])
    parser.add_argument("--preview", metavar="FILE", help="draw the picture to a file and send nothing")
    parser.add_argument("--force", action="store_true", help="send even if nothing changed")
    options = parser.parse_args(argv)

    if options.preview:
        view = load_view(Path.home() / ".claude/.statusline-usage-cache", time.time())
        if view is None:
            print("no usage to show: is the Claude Usage app running?", file=sys.stderr)
            return 1
        render(view).save(options.preview)
        return 0

    folder = Path.home() / ".local/state/rt75-usage"
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0
        return _update(folder, options.force)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
