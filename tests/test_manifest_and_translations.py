"""Validation tests for manifest.json, hacs.json, and translation files."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INTEGRATION_DIR = ROOT / "custom_components" / "homewizard_lite"


def _flatten_keys(obj: dict, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for key, value in obj.items():
        full_key = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            keys.update(_flatten_keys(value, full_key))
        else:
            keys.add(full_key)
    return keys


def test_manifest_json_valid() -> None:
    """manifest.json contains required Home Assistant integration metadata."""
    manifest = json.loads((INTEGRATION_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["domain"] == "homewizard_lite"
    assert manifest["name"] == "HomeWizard Lite"
    assert manifest["config_flow"] is True
    assert "version" in manifest


def test_hacs_json_valid() -> None:
    """hacs.json exists and contains required HACS metadata."""
    hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
    assert hacs["name"] == "HomeWizard Lite"
    assert hacs["render_readme"] is True


def test_translations_have_matching_keys() -> None:
    """strings.json, English, and German translation files share the same key structure."""
    strings = json.loads((INTEGRATION_DIR / "strings.json").read_text(encoding="utf-8"))
    en = json.loads((INTEGRATION_DIR / "translations" / "en.json").read_text(encoding="utf-8"))
    de = json.loads((INTEGRATION_DIR / "translations" / "de.json").read_text(encoding="utf-8"))
    assert _flatten_keys(strings) == _flatten_keys(en) == _flatten_keys(de)
