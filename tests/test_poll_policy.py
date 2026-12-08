"""Unit tests for the polling policy that decides how often we talk to a vacuum."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

NOW = datetime(2026, 12, 9, 12, 0, 0, tzinfo=timezone.utc)
CACHE = timedelta(seconds=30)
MIN_GAP = timedelta(seconds=20)
SLOW = timedelta(minutes=10)


def test_slow_traits_due_when_never_polled(poll_policy):
    """Entities need a first value, so an unpolled group is always due."""
    assert poll_policy.slow_traits_due(None, NOW, SLOW)


def test_slow_traits_not_due_within_interval(poll_policy):
    """Polling settings again a minute later is wasted traffic."""
    assert not poll_policy.slow_traits_due(NOW - timedelta(minutes=3), NOW, SLOW)


def test_slow_traits_due_at_interval_boundary(poll_policy):
    """The interval itself is enough to make a poll due."""
    assert poll_policy.slow_traits_due(NOW - SLOW, NOW, SLOW)


def _due(poll_policy, *, in_cleaning: bool, state_changed: bool, seconds: float) -> bool:
    return poll_policy.map_refresh_due(
        in_cleaning=in_cleaning,
        state_changed=state_changed,
        since_last_attempt=timedelta(seconds=seconds),
        cache_interval=CACHE,
        min_interval=MIN_GAP,
    )


def test_idle_with_unchanged_state_never_refreshes_map(poll_policy):
    """Do not re-download and re-parse the map of a docked robot."""
    assert not _due(poll_policy, in_cleaning=False, state_changed=False, seconds=3600)


def test_cleaning_refreshes_map_once_interval_elapsed(poll_policy):
    """A working robot should show its progress."""
    assert _due(poll_policy, in_cleaning=True, state_changed=False, seconds=31)


def test_cleaning_does_not_refresh_map_every_poll(poll_policy):
    """Fifteen second local polling must not mean twice the map downloads."""
    assert not _due(poll_policy, in_cleaning=True, state_changed=False, seconds=15)


def test_state_change_refreshes_map_when_floor_elapsed(poll_policy):
    """A robot that moved to another map is worth an immediate refresh."""
    assert _due(poll_policy, in_cleaning=False, state_changed=True, seconds=120)


def test_state_change_burst_is_rate_limited(poll_policy):
    """A cleaning run fires several transitions in a row; refresh only one."""
    assert not _due(poll_policy, in_cleaning=False, state_changed=True, seconds=4)


def test_below_floor_never_refreshes(poll_policy):
    """Below the floor there is no state-change refresh at all."""
    for seconds in (0, 5, 19.9):
        assert not _due(poll_policy, in_cleaning=False, state_changed=True, seconds=seconds)


def test_floor_boundary_is_inclusive_at_min_gap(poll_policy):
    """At the floor the refresh is allowed."""
    assert _due(poll_policy, in_cleaning=False, state_changed=True, seconds=20)
