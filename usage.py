"""Reads the Claude Usage app's cache file and works out exactly what the screen should show."""

import math
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

SESSION = 5 * 3600
WEEK = 7 * 24 * 3600
STALE_AFTER = 3600
NOT_UPDATED = "not updated"


@dataclass(frozen=True)
class Bar:
    percent: int
    colour: str
    reset_label: str
    reset_at: int | None  # epoch seconds, rounded to the minute


@dataclass(frozen=True)
class View:
    corner: str
    session: Bar | None
    week: Bar | None


def pace_colour(percent: float, reset_at: float | None, window: int, now: float) -> str:
    """Colour for where usage will be at the reset if it carries on at the same rate."""
    elapsed = window - (reset_at - now) if reset_at is not None else 0
    if elapsed < 0.03 * window:  # too early in the window to project from
        return "red" if percent >= 90 else "green"
    projected = percent * window / elapsed
    if projected < 75:
        return "green"
    if projected < 90:
        return "yellow"
    if projected < 100:
        return "orange"
    return "red"


def _percent(text: str | None) -> float | None:
    try:
        value = float(text or "")
    except ValueError:
        return None
    return max(0.0, value) if math.isfinite(value) else None


def _reset(text: str | None) -> int | None:
    try:
        return round(datetime.fromisoformat(text or "").timestamp() / 60) * 60
    except ValueError:
        return None


def _bar(percent: str | None, reset: str | None, window: int, label: str, now: float) -> Bar | None:
    used, reset_at = _percent(percent), _reset(reset)
    if used is None:
        return None
    if reset_at is not None and reset_at <= now:  # the limit has reset since the file was written
        used, reset_at = 0.0, None
    when = datetime.fromtimestamp(reset_at).strftime(label) if reset_at else "-"
    return Bar(round(used), pace_colour(used, reset_at, window, now), f"resets {when}", reset_at)


def _corner(session: Bar, now: float) -> str:
    if session.reset_at is None:
        return ""
    hours = int((session.reset_at - now) // 3600)
    return f"{hours}h" if hours else "<1h"


def load_view(path: Path, now: float) -> View | None:
    """What to show, or None if the file is missing or unusable."""
    try:
        lines = path.read_text().splitlines()
        values = dict(line.split("=", 1) for line in lines if "=" in line)
        written = float(values["TIMESTAMP"])
    except (OSError, ValueError, KeyError):
        return None
    stale = now - written > STALE_AFTER
    if stale:  # freeze the clock, so that an old file always gives the same view
        now = written + STALE_AFTER
    session = _bar(values.get("UTILIZATION"), values.get("RESETS_AT"), SESSION, "%H:%M", now)
    if session is None:
        return None
    week = _bar(values.get("WEEKLY_UTILIZATION"), values.get("WEEKLY_RESETS_AT"), WEEK, "%a %H:%M", now)
    return View(NOT_UPDATED if stale else _corner(session, now), session, week)
