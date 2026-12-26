"""Feature flag loader for IntentFit add-on features."""

from __future__ import annotations

import json
from pathlib import Path

_CONFIG_PATH = Path(__file__).resolve().parent / "features_config.json"

_DEFAULTS = {
    "file_upload": True,
    "voice_input": False,
    "multilingual": False,
}


def load_feature_flags(config_path: Path | None = None) -> dict[str, bool]:
    """Load on/off switches for add-on features from features_config.json."""
    path = config_path or _CONFIG_PATH
    flags = dict(_DEFAULTS)
    if not path.is_file():
        return flags
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        for key in _DEFAULTS:
            if key in raw:
                flags[key] = bool(raw[key])
    except Exception:
        pass
    return flags


def is_feature_enabled(name: str, config_path: Path | None = None) -> bool:
    """Return True when the named add-on feature is enabled in config."""
    return bool(load_feature_flags(config_path).get(name, False))
