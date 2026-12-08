"""Packaging and translation invariants that are cheap to check but break silently.

These caught two real defects after the 2.0.0 re-basing: the manifest carried a
`homeassistant` key that is not part of the manifest schema, and 43 of 50
translation files still used the upstream `entity.vacuum.roborock` key, so every
vacuum state string disappeared at runtime once the domain changed.
"""
from __future__ import annotations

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


def test_manifest_requirements_are_pinned():
    """Unpinned or ranged requirements make installs non-reproducible."""
    requirements = _manifest()["requirements"]
    assert requirements
    for requirement in requirements:
        assert "==" in requirement, requirement


def test_manifest_version_is_a_release():
    """HACS only offers updates for versions it can parse."""
    assert re.fullmatch(r"\d+\.\d+\.\d+", _manifest()["version"])


def test_hacs_metadata_is_usable():
    """HACS needs a display name and a minimum Home Assistant version."""
    hacs = json.loads((REPO_ROOT / "hacs.json").read_text(encoding="utf-8"))
    assert hacs["name"].startswith("Roborock")
    assert re.fullmatch(r"\d{4}\.\d+\.\d+", hacs["homeassistant"])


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
