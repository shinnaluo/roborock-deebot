"""Polling policy for the V1 coordinator.

How often the integration talks to a vacuum is the main cost it imposes: every
request is a round trip that is slow over the cloud, wakes the device radio and
counts against Roborock's rate limits.

The rules live here as pure functions over timestamps so they can be unit
tested without Home Assistant, a Roborock account or a real device.
"""

from __future__ import annotations

from datetime import datetime, timedelta


def slow_traits_due(
    last_refresh: datetime | None,
    now: datetime,
    interval: timedelta,
) -> bool:
    """Return whether the settings-only trait group is due for a refresh.

    ``None`` means it has never been polled, which is always due: entities need
    a first value before they can show anything.
    """
    return last_refresh is None or now - last_refresh >= interval


def map_refresh_due(
    *,
    in_cleaning: bool,
    state_changed: bool,
    since_last_attempt: timedelta,
    cache_interval: timedelta,
    min_interval: timedelta,
) -> bool:
    """Return whether the map image should be fetched again.

    There are two independent reasons to refresh: the robot is still working and
    the cached image is older than ``cache_interval``, or its state just changed,
    which may mean it moved to a different map.

    The state-change path is kept behind ``min_interval`` because one cleaning
    run produces a burst of transitions (going to target, washing the mop,
    returning, docking) within seconds, and each refresh re-downloads the map
    image and re-parses it.
    """
    if in_cleaning and since_last_attempt > cache_interval:
        return True
    return state_changed and since_last_attempt >= min_interval
