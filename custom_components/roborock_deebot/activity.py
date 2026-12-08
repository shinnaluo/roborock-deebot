"""Mapping from Roborock status codes to Home Assistant vacuum activities.

``vacuum.py`` used to keep this table inline, next to a Home Assistant import,
which meant a missing entry could only be found on a real robot. Split out here
so the table is plain data: the keys are ``RoborockStateCode`` member names and
the values are ``VacuumActivity`` raw values. ``vacuum.py`` turns each value into
the enum member, the tests can check the table without Home Assistant installed.

The V1 status code list is 43 members wide. Earlier tables covered 23 of them,
so a robot that was mopping reported no activity at all and Home Assistant fell
back to "unknown".
"""
from __future__ import annotations

#: ``RoborockStateCode`` member name -> ``VacuumActivity`` raw value.
#: ``unknown`` is deliberately absent: an unrecognised code should read as
#: "unknown" instead of being disguised as a concrete activity.
STATE_NAME_TO_ACTIVITY: dict[str, str] = {
    "starting": "idle",
    "charger_disconnected": "idle",
    "idle": "idle",
    "remote_control_active": "cleaning",
    "cleaning": "cleaning",
    "returning_home": "returning",
    "manual_mode": "cleaning",
    "charging": "docked",
    "charging_problem": "error",
    "paused": "paused",
    "spot_cleaning": "cleaning",
    "error": "error",
    "shutting_down": "idle",
    "updating": "docked",
    "docking": "returning",
    "going_to_target": "cleaning",
    "zoned_cleaning": "cleaning",
    "segment_cleaning": "cleaning",
    "emptying_the_bin": "docked",
    "washing_the_mop": "docked",
    "washing_the_mop_2": "docked",
    "going_to_wash_the_mop": "returning",
    "in_call": "idle",
    "mapping": "cleaning",
    "egg_attack": "idle",
    "patrol": "cleaning",
    "attaching_the_mop": "docked",
    "detaching_the_mop": "docked",
    "charging_complete": "docked",
    "device_offline": "error",
    "locked": "idle",
    "air_drying_stopping": "docked",
    # Mopping group (6301-6310). These are what a P30 Pro reports while it
    # mops; without them every mopping job showed up as "unknown".
    "robot_status_mopping": "cleaning",
    "clean_mop_cleaning": "docked",
    "clean_mop_mopping": "cleaning",
    "segment_mopping": "cleaning",
    "segment_clean_mop_cleaning": "docked",
    "segment_clean_mop_mopping": "cleaning",
    "zoned_mopping": "cleaning",
    "zoned_clean_mop_cleaning": "docked",
    "zoned_clean_mop_mopping": "cleaning",
    "back_to_dock_washing_duster": "returning",
}

#: Every ``RoborockStateCode`` member, kept here so a library upgrade that adds
#: a state is caught by a test instead of by an "unknown" entity.
KNOWN_STATE_NAMES: frozenset[str] = frozenset(
    {
        "unknown",
        "starting",
        "charger_disconnected",
        "idle",
        "remote_control_active",
        "cleaning",
        "returning_home",
        "manual_mode",
        "charging",
        "charging_problem",
        "paused",
        "spot_cleaning",
        "error",
        "shutting_down",
        "updating",
        "docking",
        "going_to_target",
        "zoned_cleaning",
        "segment_cleaning",
        "emptying_the_bin",
        "washing_the_mop",
        "washing_the_mop_2",
        "going_to_wash_the_mop",
        "in_call",
        "mapping",
        "egg_attack",
        "patrol",
        "attaching_the_mop",
        "detaching_the_mop",
        "charging_complete",
        "device_offline",
        "locked",
        "air_drying_stopping",
        "robot_status_mopping",
        "clean_mop_cleaning",
        "clean_mop_mopping",
        "segment_mopping",
        "segment_clean_mop_cleaning",
        "segment_clean_mop_mopping",
        "zoned_mopping",
        "zoned_clean_mop_cleaning",
        "zoned_clean_mop_mopping",
        "back_to_dock_washing_duster",
    }
)
