import json
import os
from typing import Any, Dict
from core.paths import get_settings_path

DEFAULT_SETTINGS = {
    "folder_sets": {},
    "search_locations": [],
    "last_folder_set": "",
    "filters": {
        "file_groups": {},
        "custom_extensions": ""
    },
    "preview": {
        "enable_dwg_conversion": True,
        "use_temp_cache": True
    },
    "theme": "System"
}

def load_settings() -> Dict[str, Any]:
    path = get_settings_path()
    if not os.path.exists(path):
        return DEFAULT_SETTINGS.copy()

    with open(path, "r", encoding="utf-8") as f:
        loaded = json.load(f)

    settings = DEFAULT_SETTINGS.copy()
    settings.update(loaded)
    return settings

def save_settings(settings: Dict[str, Any]) -> None:
    path = get_settings_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=4)
