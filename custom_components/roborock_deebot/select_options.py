"""Option-list helpers for the Roborock select entities.

``SelectEntity.state`` in Home Assistant returns ``None`` when the reported
value is not one of the entity's options, so an entity whose library option
list is narrower than the library's value lookup shows up as "unknown" even
though the device happily reported a setting. ``python-roborock`` has such a
hole for the water box: ``water_mode_options`` lists the eight slider ranges
(200, 221 ... 250) while ``water_mode_name`` also resolves 210 to
``smart_water``, which is what a P30 Pro reports when "smart water" is on.

The rules live here as plain functions so they can be unit tested without Home
Assistant or a real robot.
"""

from __future__ import annotations


def options_with_current(options: list[str], current: str | None) -> list[str]:
    """Return the options, extended with the value the device is reporting.

    Only the reported value is appended: everything else keeps coming from the
    library so modes the device does not support are never offered. The value
    stays selectable (re-sending it is harmless), which keeps it in the option
    list instead of letting Home Assistant hide the state.
    """
    if current is None or current in options:
        return options
    return [*options, current]


def water_mode_code(
    name: str, mapping: dict[int, str], extra: dict[str, int] | None = None
) -> int:
    """Return the raw water-box code for a display name.

    ``mapping`` is ``water_mode_mapping`` (code -> display name). ``extra``
    holds the modes the library resolves but does not return as options; those
    can still be selected once the device reports them.
    """
    for code, display_name in mapping.items():
        if display_name == name:
            return code
    if extra and (code := extra.get(name)) is not None:
        return code
    raise KeyError(name)
