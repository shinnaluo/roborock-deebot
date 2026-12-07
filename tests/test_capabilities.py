"""Tests for the device capability helpers."""
from __future__ import annotations

from roborock import RoborockDockTypeCode
from roborock.containers import Status

from custom_components.roborock_deebot.capabilities import (
    DOCK_P30_PRO,
    cache_field,
    dock_capabilities,
    dust_collection_code,
    has_mop,
    has_separate_mop,
    map_labels,
)


def test_no_dock_reports_no_actions():
    """A robot without a base station gets no dock entities."""
    assert not dock_capabilities(None).present
    assert not dock_capabilities(RoborockDockTypeCode.no_dock).present


def test_p30_pro_dock_is_fully_equipped():
    """The P30 Pro dock washes, empties and dries, even though 49 is not in the library."""
    dock = dock_capabilities(DOCK_P30_PRO)
    assert dock.wash_mop is True
    assert dock.collect_dust is True
    assert dock.dry_mop is True
    assert dock.present is True


def test_unknown_dock_code_falls_back_to_a_full_dock():
    """A dock newer than the pinned library still exposes its actions."""
    dock = dock_capabilities(RoborockDockTypeCode.unknown)
    assert dock.wash_mop is True
    assert dock.collect_dust is True
    assert dock.dry_mop is True


def test_dust_only_dock():
    """An S7-class auto empty dock can only empty the bin."""
    dock = dock_capabilities(RoborockDockTypeCode.auto_empty_dock)
    assert dock.collect_dust is True
    assert dock.wash_mop is False
    assert dock.dry_mop is False


def test_wash_and_fill_dock():
    """An S7 MaxV Ultra class dock washes, empties and dries the mop."""
    dock = dock_capabilities(RoborockDockTypeCode.empty_wash_fill_dock)
    assert dock.wash_mop is True
    assert dock.collect_dust is True
    assert dock.dry_mop is True


def test_dock_capabilities_accept_plain_ints():
    """Codes can arrive as plain ints from a newer device."""
    assert dock_capabilities(int(RoborockDockTypeCode.p10_dock)).wash_mop is True
    assert dock_capabilities(999).collect_dust is True


def test_has_mop_uses_reported_hardware():
    """Mop detection no longer depends on a model whitelist."""
    assert has_mop(Status(water_box_status=1)) is True
    assert has_mop(Status(water_box_mode=None)) is False
    assert has_mop(None) is False


def test_has_separate_mop():
    """Only carriages report a carriage status."""
    assert has_separate_mop(Status(water_box_carriage_status=1)) is True
    assert has_separate_mop(Status(water_box_status=1)) is False


def test_map_labels_are_unique():
    """Duplicate map names stay selectable."""
    labels = map_labels({0: "Home", 1: "Home", 2: "Office"})
    assert labels == {"Home": 0, "Home (1)": 1, "Office": 2}


def test_map_labels_handles_missing_names():
    """An unnamed map still gets a label."""
    assert map_labels({3: ""}) == {"Map 3": 3}
    assert map_labels(None) == {}


def test_dust_collection_code_reads_dict_and_list_payloads():
    """Firmware answers with either a dict or a one element list."""
    assert dust_collection_code({"mode": 1}) == 1
    assert dust_collection_code([{"mode": 4}]) == 4
    assert dust_collection_code([[{"mode": 2}]]) is None
    assert dust_collection_code(None) is None


def test_cache_field_ignores_missing_keys():
    """A payload without the expected field is reported as unknown."""
    assert cache_field({"status": 1}, "status") == 1
    assert cache_field({"mode": 1}, "status") is None
    assert cache_field("nonsense", "status") is None
