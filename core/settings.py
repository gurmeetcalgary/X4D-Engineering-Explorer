import json
import os
from copy import deepcopy
from typing import Any, Dict
from core.paths import get_settings_path

DEFAULT_SETTINGS = {
    "folder_sets": {},
    "saved_searches": {},
    "search_locations": [],
    "last_folder_set": "",
    "last_saved_search": "",
    "filters": {
        "preset": "None",
        "selected_extensions": [],
        "custom_extensions": "",
        "search_subfolders": True
    },
    "preview": {
        "enable_dwg_conversion": True,
        "use_temp_cache": True
    },
    "theme": "System"
}

def _deep_merge(defaults, loaded):
    result = deepcopy(defaults)
    for key, value in loaded.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result

def load_settings() -> Dict[str, Any]:
    path = get_settings_path()
    if not os.path.exists(path):
        return deepcopy(DEFAULT_SETTINGS)

    with open(path, "r", encoding="utf-8") as f:
        loaded = json.load(f)

    return _deep_merge(DEFAULT_SETTINGS, loaded)

def save_settings(settings: Dict[str, Any]) -> None:
    path = get_settings_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=4)
