"""Packaging and translation invariants that are cheap to check but break silently.

These caught two real defects after the 2.0.0 re-basing: the manifest carried a
`homeassistant` key that is not part of the manifest schema, and 43 of 50
translation files still used the upstream `entity.vacuum.roborock` key, so every
vacuum state string disappeared at runtime once the domain changed.
"""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest

INTEGRATION = Path(__file__).parent.parent / "custom_components" / "roborock_deebot"
REPO_ROOT = INTEGRATION.parent.parent
TRANSLATIONS = INTEGRATION / "translations"

# Keys Home Assistant loads from `manifest.json`; anything else is ignored.
KNOWN_MANIFEST_KEYS = {
    "domain",
    "name",
    "codeowners",
    "config_flow",
    "connectivity",
    "dhcp",
    "dependencies",
    "after_dependencies",
    "documentation",
    "integration_type",
    "iot_class",
    "issue_tracker",
    "loggers",
    "quality_scale",
    "requirements",
    "single_config_entry",
    "ssdp",
    "version",
    "zeroconf",
}


def _manifest() -> dict:
    return json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))


def _flatten(data: dict, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for key, value in data.items():
        path = f"{prefix}{key}"
        keys.add(path)
        if isinstance(value, dict):
            keys |= _flatten(value, f"{path}.")
    return keys


def test_manifest_domain_matches_folder():
    """HA requires the domain to equal the component directory name."""
    assert _manifest()["domain"] == INTEGRATION.name


def test_manifest_has_no_unknown_keys():
    """Unknown keys are silently ignored, so mistakes stay hidden."""
    assert set(_manifest()) <= KNOWN_MANIFEST_KEYS


def test_manifest_requirements_ask_for_a_minimum():
    """hassfest rejects pinning a package Home Assistant already depends on.

    A hard `==` makes this integration and the built-in one fight over the same
    library, so the manifest asks for a floor and follows Home Assistant's pin.
    """
    for requirement in _manifest()["requirements"]:
        assert "==" not in requirement, requirement
        assert ">=" in requirement, requirement


def test_manifest_version_is_a_release():
    """HACS only offers updates for versions it can parse."""
    assert re.fullmatch(r"\d+\.\d+\.\d+", _manifest()["version"])


def test_hacs_metadata_is_usable():
    """HACS needs a display name and a minimum Home Assistant version."""
    hacs = json.loads((REPO_ROOT / "hacs.json").read_text(encoding="utf-8"))
    assert hacs["name"].startswith("Roborock")
    assert re.fullmatch(r"\d{4}\.\d+\.\d+", hacs["homeassistant"])


def test_hacs_installs_from_the_release_asset():
    """HACS must install the ZIP the release workflow builds.

    Without `zip_release`/`filename`, HACS installs from the repository archive
    and the asset the release workflow spends three steps building is never
    used, so the two have to name the same file.
    """
    hacs = json.loads((REPO_ROOT / "hacs.json").read_text(encoding="utf-8"))
    workflow = (REPO_ROOT / ".github" / "workflows" / "release.yml").read_text(
        encoding="utf-8"
    )
    built = re.search(r"zip (\S+\.zip)", workflow)
    assert built is not None, "the release workflow no longer builds a ZIP"
    assert hacs["zip_release"] is True
    assert hacs["filename"] == built.group(1)


@pytest.mark.parametrize("path", sorted(TRANSLATIONS.glob("*.json")), ids=lambda p: p.name)
def test_translation_files_are_valid_json(path: Path):
    """A single malformed file makes the whole language fail to load."""
    assert isinstance(json.loads(path.read_text(encoding="utf-8")), dict)


@pytest.mark.parametrize("path", sorted(TRANSLATIONS.glob("*.json")), ids=lambda p: p.name)
def test_translations_use_the_forked_vacuum_key(path: Path):
    """Vacuum state strings live under the entity translation key, i.e the domain."""
    vacuum = json.loads(path.read_text(encoding="utf-8")).get("entity", {}).get("vacuum")
    if not vacuum:
        pytest.skip("language has no vacuum strings yet")
    assert "roborock" not in vacuum
    assert INTEGRATION.name in vacuum


def test_runtime_english_matches_source_strings():
    """`translations/en.json` is what runs; `strings.json` is a dev artifact."""
    runtime = _flatten(
        json.loads((TRANSLATIONS / "en.json").read_text(encoding="utf-8"))
    )
    source = _flatten(json.loads((INTEGRATION / "strings.json").read_text(encoding="utf-8")))
    assert runtime == source


def test_chinese_translation_covers_entities_we_add():
    """Keys added for this fork should not fall back to English."""
    zh_hans = json.loads((TRANSLATIONS / "zh-Hans.json").read_text(encoding="utf-8"))
    assert "task_active" in zh_hans["entity"]["binary_sensor"]
    assert "legacy_entry" in zh_hans["exceptions"]


# `entity.sensor.status.state` is shared by two sensors: the V1 status sensor
# reports `RoborockStateCode` members, and the Q10 status sensor takes its
# options from `YXDeviceState.keys()`. Upstream keeps both halves in one block,
# so the translations have to hold the union. 2.0.2 dropped the Q10 half as
# "dead keys" -- they were only dead for V1 -- and a Q10 robot then showed raw
# enum values in the diagnostic sensor.
Q10_STATUS_NAMES = {
    "mopping",
    "relocating",
    "saving_map",
    "sleeping",
    "sweep_and_mop",
    "sweeping",
    "transitioning",
    "waiting_to_charge",
}


def test_status_translation_covers_every_status_code(activity):
    """The status table must cover both status sensors and follow the library.

    The 6301-6310 mopping states and the Q10 names went missing at different
    times, and each time a real robot showed the raw enum name instead of a
    translated state.
    """
    source = json.loads((INTEGRATION / "strings.json").read_text(encoding="utf-8"))
    states = set(source["entity"]["sensor"]["status"]["state"])
    assert states == activity.KNOWN_STATE_NAMES | Q10_STATUS_NAMES


@pytest.mark.parametrize("name", ["en.json", "zh-Hans.json", "zh-Hant.json"])
def test_primary_translations_keep_the_q10_status_names(name):
    """Guard the keys a future "clean up dead keys" pass is most likely to drop."""
    data = json.loads((TRANSLATIONS / name).read_text(encoding="utf-8"))
    states = data["entity"]["sensor"]["status"]["state"]
    missing = Q10_STATUS_NAMES - set(states)
    assert not missing, f"{name}: {sorted(missing)}"


def test_chinese_translation_covers_every_entity():
    """A missing name is shown in English, which reads as a half translated UI."""
    english = json.loads((TRANSLATIONS / "en.json").read_text(encoding="utf-8"))
    chinese = json.loads((TRANSLATIONS / "zh-Hans.json").read_text(encoding="utf-8"))
    for platform, strings in english["entity"].items():
        missing = set(strings) - set(chinese["entity"].get(platform, {}))
        assert not missing, f"{platform}: {sorted(missing)}"


def test_status_sensor_options_use_the_full_name_list():
    """`RoborockStateCode.keys()` silently drops one state.

    The mapping is keyed by display name and `washing_the_mop_2` shares the
    display name of `washing_the_mop`, so the key list has 42 entries while the
    sensor reports `state.name` (43). Home Assistant then rejected
    `washing_the_mop_2` with "value not in the list of options provided" on
    every update, which is a state a P30 Pro reports mid-job.
    """
    source = (INTEGRATION / "sensor.py").read_text(encoding="utf-8")
    assert "options=RoborockStateCode.keys()" not in source
    assert "options=list(STATE_NAMES)" in source


def test_license_is_single_and_apache():
    """GPL-3.0, Apache-2.0 and an MIT claim used to coexist in one repo."""
    license_text = (REPO_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "Apache License" in license_text
    assert not (REPO_ROOT / "LICENSE-APACHE").exists()


def test_component_modules_compile():
    """2.0.1 shipped `except TypeError, ValueError, OverflowError:`.

    Home Assistant imports each platform lazily, so a syntax error in one file
    does not fail the config entry: the platform just never loads and the
    entities silently disappear.
    """
    for path in sorted(INTEGRATION.glob("*.py")):
        compile(path.read_text(encoding="utf-8"), str(path), "exec")


def test_every_button_press_refreshes_the_coordinator():
    """A press changes device state, so the button must ask for a refresh.

    `ConsumableTrait.reset_consumable` refreshes the trait's own values but
    never notifies Home Assistant, so a press that does not request a refresh
    leaves the sibling wear sensors on their previous value until the next
    poll. `RoborockResolveDockErrorButtonEntity` already refreshes
    itself; this keeps the other press paths from drifting away from it.
    """
    text = (INTEGRATION / "button.py").read_text(encoding="utf-8")
    presses = [
        node
        for node in ast.walk(ast.parse(text))
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "async_press"
    ]
    assert presses, "button.py should define async_press handlers"
    missing = []
    for node in presses:
        segment = ast.get_source_segment(text, node) or ""
        if "async_request_refresh" not in segment and "async_refresh" not in segment:
            missing.append(node.lineno)
    assert not missing, f"async_press without a refresh at lines {missing}"


PLATFORM_MODULES = (
    "binary_sensor.py",
    "button.py",
    "image.py",
    "number.py",
    "select.py",
    "sensor.py",
    "switch.py",
    "time.py",
    "vacuum.py",
)

BARE_ENTITY_BASES = {"RoborockEntity", "RoborockEntityV1"}


def test_no_platform_entity_bypasses_the_coordinator():
    """Every platform entity must inherit the coordinated base class.

    `Entity.available` is `True` unless something overrides it, and neither
    `RoborockEntity` nor `RoborockEntityV1` does, so an entity built on them
    keeps reporting "available" while the robot is offline and every
    coordinated sibling has already gone unavailable. Both bases are also
    plain `Entity`, which is why three separate rounds had to add a manual
    `async_request_refresh` after a write. Only `entity.py` defines them.
    """
    offenders = []
    for module in PLATFORM_MODULES:
        text = (INTEGRATION / module).read_text(encoding="utf-8")
        for cls in [
            node for node in ast.walk(ast.parse(text)) if isinstance(node, ast.ClassDef)
        ]:
            bases = {base.id for base in cls.bases if isinstance(base, ast.Name)}
            if bases & BARE_ENTITY_BASES:
                offenders.append(f"{module}:{cls.lineno} {cls.name}")
    assert not offenders, f"entities without a coordinator base: {offenders}"


def test_every_switch_toggle_reports_its_new_state():
    """A toggle changes device state, so the entity must report it.

    The four V1 settings switches are backed by traits that update themselves
    optimistically (`ChildLockTrait.enable` just sets `lock_status = 1`) without
    notifying Home Assistant, and those traits sit in the slow polling group
    (10 minutes). A toggle that neither requests a refresh nor writes its own
    state therefore leaves the UI on the old value, which reads as "the press
    did nothing" and invites a second press. Classes that subscribe to a trait
    update listener in `async_added_to_hass` (the Q10 traits push their state)
    are exempt.
    """
    text = (INTEGRATION / "switch.py").read_text(encoding="utf-8")
    problems = []
    for cls in [
        node for node in ast.walk(ast.parse(text)) if isinstance(node, ast.ClassDef)
    ]:
        methods = {
            node.name: ast.get_source_segment(text, node) or ""
            for node in cls.body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        }
        toggles = [name for name in ("async_turn_on", "async_turn_off") if name in methods]
        if not toggles:
            continue
        if "add_update_listener" in methods.get("async_added_to_hass", ""):
            continue
        for name in toggles:
            if not any(
                marker in methods[name]
                for marker in (
                    "async_request_refresh",
                    "async_write_ha_state",
                    "self.send(",
                )
            ):
                problems.append(f"{cls.name}.{name}")
    assert not problems, f"toggle handlers that never report the new state: {problems}"


def test_upstream_metadata_leftovers_are_gone():
    """`package.yaml` and `project.inlang.json` described the component wrongly."""
    for name in ("package.yaml", "project.inlang.json"):
        assert not (REPO_ROOT / name).exists(), name


def _services_yaml() -> dict:
    import yaml

    return yaml.safe_load((INTEGRATION / "services.yaml").read_text(encoding="utf-8"))


def test_dyad_error_options_keep_every_member():
    """`DyadError.keys()` silently drops one code, like the status mapping did.

    Two members share the display name `battery_temperature_protection`, so the
    key list has 17 entries while the library reports the member name of all 18.
    Home Assistant then raised "value not in the list of options provided" on
    every update while that code was active.
    """
    source = (INTEGRATION / "sensor.py").read_text(encoding="utf-8")
    assert "options=DyadError.keys()" not in source
    assert "options=DYAD_ERROR_NAMES" in source
    assert "[error.name for error in DyadError]" in source


def test_water_mode_options_match_the_reported_value():
    """The mop intensity select must offer the same names it reports back.

    `StatusTrait.water_mode_name` and `water_mode_mapping` both speak display
    names, while `WaterModes.value` is the member name; on water-slide devices
    four members differ (`pure_water_flow_small` is shown as `low`, ...). With
    member-name options the current option fell outside the option list, and
    choosing one of those four raised KeyError in the display-name keyed
    `parameter_lambda`. The sibling `mop_mode` description already builds its
    options from `display_name` for the same reason.
    """
    source = (INTEGRATION / "select.py").read_text(encoding="utf-8")
    assert "mode.value for mode in api.status.water_mode_options" not in source
    assert "mode.display_name for mode in api.status.water_mode_options" in source
    assert "api.status.water_mode_name" in source


def test_mop_intensity_translation_covers_every_slide_mode():
    """Every option the water-slide select offers needs a translated label.

    `get_water_modes` returns the eight slide modes for water-slide devices
    (the P30 Pro is one), and `water_mode_options` turns their `display_name`
    into the option list. Home Assistant falls back to the raw option string
    when `entity.select.mop_intensity.state` has no entry, so a missing
    `gentle` showed the English word `gentle` in a Chinese UI. The list is
    hardcoded here because the tests run without the roborock library.
    """
    slide_modes = [
        "off",
        "slight",
        "low",
        "gentle",
        "medium",
        "moderate",
        "high",
        "extreme",
    ]
    for name in ("en.json", "zh-Hans.json", "zh-Hant.json"):
        states = json.loads((TRANSLATIONS / name).read_text(encoding="utf-8"))[
            "entity"
        ]["select"]["mop_intensity"]["state"]
        missing = [mode for mode in slide_modes if mode not in states]
        assert not missing, f"{name} 缺少拖地强度文案: {missing}"


def test_dock_error_translation_covers_every_code():
    """Every dock error the library can report needs a label.

    `_dock_error_value_fn` returns `dock_error_status.name`, and the sensor's
    options are `RoborockDockErrorCode.keys()`, which lists twelve members. The
    translation only carried seven of them, so a dock reporting the auto-empty
    fan or voltage failure, a jammed maintenance brush or a missing
    dustbin/filter left the sensor showing the bare key in any language. The
    list is hardcoded here because the tests run without the roborock library.
    """
    dock_codes = [
        "auto_empty_dock_fan_error",
        "auto_empty_dock_voltage_error",
        "cleaning_tank_full_or_blocked",
        "dirty_tank_latch_open",
        "duct_blockage",
        "maintenance_brush_jammed",
        "no_dustbin",
        "no_dustbin_or_filter",
        "ok",
        "waste_water_tank_full",
        "water_empty",
    ]
    # `unknown` (-1) is the sentinel Home Assistant renders as its own unknown
    # state, so it deliberately has no string.
    for name in ("strings.json", "translations/en.json", "translations/zh-Hans.json", "translations/zh-Hant.json"):
        data = json.loads((REPO_ROOT / "custom_components" / "roborock_deebot" / name).read_text(encoding="utf-8"))
        states = data["entity"]["sensor"]["dock_error"]["state"]
        missing = [code for code in dock_codes if code not in states]
        assert not missing, f"{name} 缺少基座错误文案: {missing}"


def test_mop_intensity_translation_covers_smart_water():
    """`water_mode_name` reports `smart_water` for code 210, the P30 Pro's mode.

    `get_water_slide_mode_name` resolves 210 to `WaterModes.SMART_WATER`, whose
    display name is `smart_water` — outside the eight slide modes, so the
    sibling test above does not cover it. Without a string the select shows the
    bare word `smart_water` in a Chinese UI.
    """
    for name in ("en.json", "zh-Hans.json", "zh-Hant.json"):
        states = json.loads((TRANSLATIONS / name).read_text(encoding="utf-8"))[
            "entity"
        ]["select"]["mop_intensity"]["state"]
        assert "smart_water" in states, f"{name} 缺少智能水量文案"


DUST_COLLECTION_MODE_NAMES = ["unknown", "smart", "light", "balanced", "max"]


def test_dust_collection_mode_translation_covers_every_member():
    """`RoborockDockDustCollectionModeCode.keys()` lists five display names.

    `value_fn` returns `mode.name` and the option list is built from `keys()`,
    so every member needs a string. `unknown` (-9999) is the library's sentinel
    for an unset value: it is not offered as a choice any more, but a dock that
    reports it still shows the state, so it keeps its string too. The list is
    hardcoded here because the tests run without the roborock library.
    """
    for path in (
        INTEGRATION / "strings.json",
        TRANSLATIONS / "en.json",
        TRANSLATIONS / "zh-Hans.json",
        TRANSLATIONS / "zh-Hant.json",
    ):
        states = json.loads(path.read_text(encoding="utf-8"))["entity"]["select"][
            "dust_collection_mode"
        ]["state"]
        missing = [member for member in DUST_COLLECTION_MODE_NAMES if member not in states]
        assert not missing, f"{path.name} 缺少集尘模式文案: {missing}"


def test_dust_collection_mode_options_skip_the_unknown_sentinel():
    """The picker must not offer `unknown`, which sends `mode: -9999`.

    `keys()` includes the sentinel so an unset value can round-trip, but the
    dock does not accept -9999 as a mode. `options_lambda` therefore filters it
    out through `options_without`; the reported value re-enters the list via
    `options_with_current`, so an unknown state stays visible.
    """
    text = (INTEGRATION / "select.py").read_text(encoding="utf-8")
    description = None
    for node in ast.walk(ast.parse(text)):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
            continue
        if node.func.id != "RoborockSelectDescription":
            continue
        keywords = {keyword.arg: keyword.value for keyword in node.keywords}
        key_node = keywords.get("key")
        if isinstance(key_node, ast.Constant) and key_node.value == "dust_collection_mode":
            description = keywords.get("options_lambda")
            break
    assert description is not None, "select.py 找不到 dust_collection_mode 描述"
    segment = ast.get_source_segment(text, description) or ""
    assert "options_without" in segment, "集尘模式应过滤 unknown 哨兵"
    assert "DUST_COLLECTION_MODE_SENTINEL" in segment, "哨兵取值应来自库枚举而非硬编码"



# A01 washer selects take their option list from `enum_class.keys()`, i.e. the
# library's display names, and `current_option` returns `value.name` from
# `convert_zeo_value`, so both sides speak the same names.  The state tables
# were carried over from a library version whose temperature enum was
# `30/40/60/90/auto/cold`, so the current names had no strings at all.
ZEO_SELECT_OPTIONS = {
    "drying_mode": ["iron", "none", "quick", "store"],
    "detergent_type": ["empty", "high", "low", "medium"],
    "mode": ["dry", "null", "treatment", "wash", "wash_and_dry"],
    "program": [
        "air_refresh",
        "anti_allergen",
        "anti_mite",
        "baby_care",
        "bath_towel",
        "bedding",
        "boiling_wash",
        "bra",
        "cotton_linen",
        "custom",
        "deep_self_clean",
        "descaling",
        "down",
        "down_clean",
        "exo_40_60",
        "flax",
        "gentle",
        "intensive",
        "jeans",
        "mixing",
        "new_clothes",
        "night",
        "null",
        "outdoor_jackets",
        "outdoors",
        "panties",
        "pet_care",
        "quick",
        "quilt_drying",
        "rack_drying",
        "rinse_and_spin",
        "sanitize",
        "season",
        "shirts",
        "silk",
        "small_things",
        "small_things_drying",
        "soaking",
        "socks",
        "spin",
        "sport_shoes",
        "sportswear",
        "stain_removal",
        "standard",
        "steam_care",
        "suit",
        "summer_quilt",
        "synthetics",
        "t_shirts",
        "timed_drying",
        "towels",
        "twenty_c",
        "underwear",
        "warming",
        "wind_breaker",
        "wool",
        "yoga",
    ],
    "rinse_times": ["high", "low", "max", "mid", "min", "none"],
    "softener_type": ["empty", "high", "low", "medium"],
    "spin_level": [
        "high",
        "low",
        "max",
        "mid",
        "none",
        "null",
        "very_high",
        "very_low",
    ],
    "temperature": [
        "high",
        "low",
        "max",
        "medium",
        "ninety_c",
        "normal",
        "null",
        "twenty_c",
    ],
}


@pytest.mark.parametrize(
    ("translation_key", "options"),
    sorted(ZEO_SELECT_OPTIONS.items()),
    ids=sorted(ZEO_SELECT_OPTIONS),
)
def test_zeo_select_translations_cover_every_option(
    translation_key: str, options: list[str]
) -> None:
    """Every washer select option needs a string in each primary language.

    Home Assistant falls back to the raw option string, so a `temperature`
    select on a Zeo washer offered `normal/low/medium/high/max/twenty_c/ninety_c`
    while the translation table only knew `30/40/60/90` — seven of the eight
    options showed the bare enum name in every language, including Chinese.
    The lists are hardcoded because the tests run without the roborock library;
    they mirror `enum_class.keys()` of the eight `RoborockSelectDescriptionA01`
    entries in `select.py`.
    """
    for name in (
        "strings.json",
        "translations/en.json",
        "translations/zh-Hans.json",
        "translations/zh-Hant.json",
    ):
        data = json.loads(
            (REPO_ROOT / "custom_components" / "roborock_deebot" / name).read_text(
                encoding="utf-8"
            )
        )
        states = data["entity"]["select"][translation_key]["state"]
        missing = [option for option in options if option not in states]
        assert not missing, f"{name}: {translation_key} 缺少 {missing}"


def test_services_target_the_forked_domain():
    """Every service must let you pick this integration's vacuum entities.

    The upstream file restricted the target to `integration: roborock`, which
    survived the domain rename. Home Assistant uses that value to filter the
    entity picker, so the fork's own vacuum was not selectable for `get_maps`,
    `set_vacuum_goto_position`, `set_vacuum_zoned_cleaning` and
    `get_vacuum_current_position`.
    """
    domain = _manifest()["domain"]
    for service, description in _services_yaml().items():
        target = (description or {}).get("target", {})
        assert target.get("entity", {}).get("integration") == domain, service
        assert target.get("entity", {}).get("domain") == "vacuum", service


def test_services_match_the_translations():
    """`services.yaml` and the translation files must list the same services."""
    services = set(_services_yaml())
    english = set(json.loads((TRANSLATIONS / "en.json").read_text(encoding="utf-8"))["services"])
    assert services == english


def test_chinese_translation_covers_every_string():
    """A missing key falls back to English, which reads as a half translated UI.

    `entity.*` names alone were not enough: the nested `state` tables of the
    washer and dryer entities, the exception messages and the repair issue
    texts had no Chinese counterpart at all.
    """
    english = _flatten(json.loads((TRANSLATIONS / "en.json").read_text(encoding="utf-8")))
    chinese = _flatten(json.loads((TRANSLATIONS / "zh-Hans.json").read_text(encoding="utf-8")))
    missing = sorted(english - chinese)
    assert not missing, missing[:10]
    extra = sorted(chinese - english)
    assert not extra, extra[:10]


def test_config_flow_abort_reasons_are_translated():
    """Every abort reason the flow can raise needs a string, or the dialog is blank.

    `config_flow.py` aborts with `already_configured` when the device is already
    in a config entry, but the translations only carried the account level
    `already_configured_account` and `wrong_account`, so adding a second entry
    for the same vacuum ended in an abort with an untranslated reason.
    """
    source = (INTEGRATION / "config_flow.py").read_text(encoding="utf-8")
    reasons = set(re.findall(r'async_abort\(\s*reason="([^"]+)"', source))
    reasons |= set(re.findall(r'_abort_if_unique_id_mismatch\(\s*reason="([^"]+)"', source))
    reasons |= set(re.findall(r'_abort_if_unique_id_configured\(\s*error="([^"]+)"', source))
    english = json.loads((TRANSLATIONS / "en.json").read_text(encoding="utf-8"))
    missing = sorted(reasons - set(english["config"]["abort"]))
    assert not missing, missing
    chinese = json.loads((TRANSLATIONS / "zh-Hans.json").read_text(encoding="utf-8"))
    assert reasons <= set(chinese["config"]["abort"])


@pytest.mark.parametrize("path", sorted(TRANSLATIONS.glob("*.json")), ids=lambda p: p.name)
def test_translations_do_not_invent_keys(path: Path):
    """Strings for states the enum never reports stay in the files forever.

    When 2.0.2 replaced the status name list, the eight names that no longer
    exist were dropped from en/zh-Hans/strings.json but kept in 26 other
    languages, so those files described states this integration cannot show.
    """
    if path.name == "en.json":
        pytest.skip("the reference language defines the set")
    english = _flatten(json.loads((TRANSLATIONS / "en.json").read_text(encoding="utf-8")))
    other = _flatten(json.loads(path.read_text(encoding="utf-8")))
    assert not (other - english), sorted(other - english)[:10]


def test_zoned_cleaning_counts_passes_the_way_the_service_documents():
    """The service counts extra passes, the protocol counts total passes.

    Home Assistant documents `repeats` as extra passes: 0 cleans the zone once
    and 2 cleans it three times. `app_zoned_clean` carries the total number of
    passes and starts at 1, so sending the raw value asked for one pass too
    few and turned 0 into a value the robot does not accept. The Q10 code path
    already sends `repeats + 1`.
    """
    source = (INTEGRATION / "vacuum.py").read_text(encoding="utf-8")
    assert "[[x1, y1, x2, y2, repeats]]" not in source
    assert "[[x1, y1, x2, y2, repeats + 1]]" in source
    assert "clean_count=repeats + 1" in source


def test_dhcp_discovery_is_declared_when_the_flow_handles_it():
    """A dhcp step is dead code unless the manifest lists the matchers.

    Home Assistant only starts dhcp discovery flows for integrations whose
    manifest carries a `dhcp` list (`homeassistant/loader.py::async_get_dhcp`
    iterates custom components and skips those without one). The port kept
    `config_flow.async_step_dhcp` but dropped the matchers, so the vacuum was
    never offered by discovery.
    """
    source = (INTEGRATION / "config_flow.py").read_text(encoding="utf-8")
    if "async def async_step_dhcp" not in source:
        return
    matchers = _manifest().get("dhcp")
    assert matchers, "config_flow handles dhcp but the manifest declares no matchers"
    for matcher in matchers:
        assert set(matcher) & {"macaddress", "hostname"}
        if (mac := matcher.get("macaddress")) is not None:
            assert mac == mac.upper(), "hassfest requires uppercase macaddress"
        if (hostname := matcher.get("hostname")) is not None:
            assert hostname == hostname.lower(), "hassfest requires lowercase hostname"

@pytest.mark.parametrize("filename", ["zh-Hans.json", "zh-Hant.json"])
def test_chinese_strings_punctuate_cleanly(filename):
    """The Chinese strings are shown verbatim, so typography has to be right.

    Three real defects slipped through: the cloud API issue quoted the device
    name with the closing mark first (`”{device_name}“`), the region hint and
    two service fields carried a space before `。`/`、`, and the traditional
    Chinese region hint had a stray `\n，`. None of them are caught by the key
    based checks because the keys were all present and correct.
    """
    data = json.loads((TRANSLATIONS / filename).read_text(encoding="utf-8"))

    def walk(obj, path=""):
        if isinstance(obj, dict):
            for key, value in obj.items():
                yield from walk(value, f"{path}.{key}" if path else key)
        elif isinstance(obj, str):
            yield path, obj

    problems = []
    for path, value in walk(data):
        if re.search(r"\s+[。，、；：！？]", value):
            problems.append(f"{path}: whitespace before a CJK punctuation mark")
        if "\u201d{" in value or "}\u201c" in value:
            problems.append(f"{path}: opening and closing quotation marks swapped")
        if "\n，" in value:
            problems.append(f"{path}: comma on its own line")
    assert not problems, problems[:5]


def _leaf_strings(data: dict, prefix: str = ""):
    for key, value in data.items():
        path = f"{prefix}{key}"
        if isinstance(value, dict):
            yield from _leaf_strings(value, f"{path}.")
        elif isinstance(value, str):
            yield path, value


def test_translation_values_are_never_blank():
    """A blank value is not a missing translation, so nothing falls back.

    `ga.json` shipped `entity.select.cleaning_cycles.state.two` as `""` next to
    its sibling `"one": "1x"`, which left the Irish UI with an empty state for
    the repeat-twice option. Home Assistant treats an empty string as a value
    that exists, so it never falls back to English.
    """
    files = [INTEGRATION / "strings.json", *(sorted(TRANSLATIONS.glob("*.json")))]
    offenders = [
        f"{path.name}:{key}"
        for path in files
        for key, value in _leaf_strings(json.loads(path.read_text(encoding="utf-8")))
        if not value.strip()
    ]
    assert not offenders, f"blank translation values: {offenders}"


def test_every_v1_trait_write_refreshes_the_coordinator():
    """V1 trait setters never tell Home Assistant that the value changed.

    `SoundVolumeTrait.set_volume` only assigns the new volume locally and
    `DoNotDisturbTrait.set_dnd_timer` / `ValleyElectricityTimerTrait.set_timer`
    call `refresh()` on the trait itself; none of them reaches Home Assistant,
    and those three traits all sit in the ten minute slow refresh group. A write
    path that only calls the setter therefore left the widget on the old value.
    """
    refresh_calls = {"async_request_refresh", "async_refresh"}
    offenders = []
    for name in ("number.py", "time.py"):
        tree = ast.parse((INTEGRATION / name).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            # Push-based traits already write the state through a listener, so
            # a Q10 entity that registers one needs no extra coordinator refresh.
            if "add_update_listener" in {
                child.func.attr
                for child in ast.walk(node)
                if isinstance(child, ast.Call)
                and isinstance(child.func, ast.Attribute)
            }:
                continue
            for item in node.body:
                if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                if not item.name.startswith("async_set_"):
                    continue
                called = {
                    child.func.attr
                    for child in ast.walk(item)
                    if isinstance(child, ast.Call)
                    and isinstance(child.func, ast.Attribute)
                }
                if called & refresh_calls:
                    continue
                offenders.append(f"{name}:{item.lineno} {node.name}.{item.name}")
    assert not offenders, f"writes that never refresh the coordinator: {offenders}"


def test_every_vacuum_command_reports_the_new_state():
    """A vacuum command changes device state, so the entity must report it.

    The Q7 pushes nothing: `Q7PropertiesApi.start_clean` and friends only send a
    command, and every value the card shows (`activity`, `fan_speed`) is read
    from `coordinator.data`, which is polled once a minute
    (`A01_UPDATE_INTERVAL`). Without a refresh the card keeps showing "docked"
    for up to a minute after "start", which reads as "the button did nothing"
    and invites a second press. The V1 entity routes its commands through
    `send()`, which already refreshes the coordinator; the Q10 entity is exempt
    because it subscribes to a push-based trait in `async_added_to_hass`.
    """
    commands = (
        "async_start",
        "async_pause",
        "async_stop",
        "async_return_to_base",
        "async_clean_spot",
        "async_locate",
        "async_set_fan_speed",
    )
    text = (INTEGRATION / "vacuum.py").read_text(encoding="utf-8")
    offenders = []
    for cls in [n for n in ast.walk(ast.parse(text)) if isinstance(n, ast.ClassDef)]:
        if "add_update_listener" in {
            child.func.attr
            for child in ast.walk(cls)
            if isinstance(child, ast.Call)
            and isinstance(child.func, ast.Attribute)
        }:
            continue
        for item in cls.body:
            if not isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if item.name not in commands:
                continue
            body = ast.get_source_segment(text, item) or ""
            # Unsupported commands are a single raise and touch no device state.
            if "ServiceNotSupported" in body and "await" not in body:
                continue
            if any(
                marker in body
                for marker in ("async_request_refresh", "async_refresh", "self.send(")
            ):
                continue
            offenders.append(f"{cls.name}.{item.name}")
    assert not offenders, f"vacuum commands that never report the new state: {offenders}"


# Values reported by `VacuumModes` (V1), `SCWindMapping` (Q7) and `YXFanLevel`
# (Q10) in python-roborock 7.26.1. A value that reaches the vacuum card without
# a state translation is rendered as the raw lowercase token.
VACUUM_FAN_SPEEDS = (
    "gentle",
    "off",
    "quiet",
    "balanced",
    "turbo",
    "max",
    "max_plus",
    "off_raise_main_brush",
    "custom",
    "smart_mode",
)


def test_vacuum_fan_speeds_have_state_translations():
    """`entity.vacuum.<domain>.state_attributes.fan_speed.state` covers them."""
    primary = (
        INTEGRATION / "strings.json",
        TRANSLATIONS / "en.json",
        TRANSLATIONS / "zh-Hans.json",
        TRANSLATIONS / "zh-Hant.json",
    )
    for path in primary:
        data = json.loads(path.read_text(encoding="utf-8"))
        segment = data["entity"]["vacuum"]["roborock_deebot"]["state_attributes"]
        states = segment["fan_speed"]["state"]
        missing = [value for value in VACUUM_FAN_SPEEDS if value not in states]
        assert not missing, f"{path.name} misses fan speed states: {missing}"


def test_the_first_map_refresh_is_not_swallowed_by_the_rate_floor():
    """The setup pass must backdate the map attempt past the rate floor.

    `last_update_state` starts out as `None`, so the very first poll always
    counts as a state change. That path is gated by `V1_MAP_REFRESH_MIN_INTERVAL`,
    so recording "now" in `_async_setup` would keep the first change inside the
    floor and drop it: a docked robot would then show no map until it happened to
    change state again.
    """
    tree = ast.parse((INTEGRATION / "coordinator.py").read_text(encoding="utf-8"))
    setup = next(
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name == "_async_setup"
    )
    assignments = [
        node
        for node in ast.walk(setup)
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Attribute)
        and node.targets[0].attr == "_last_home_update_attempt"
    ]
    assert assignments, "_async_setup has to record the map attempt"
    rhs = ast.unparse(assignments[0].value)
    assert "utcnow() -" in rhs, rhs
    assert "V1_MAP_REFRESH_MIN_INTERVAL" in rhs, rhs
