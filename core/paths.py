import os
import sys
import tempfile
import hashlib
from pathlib import Path

APP_NAME = "X4D Engineering Explorer"
SETTINGS_FILE = "settings.json"

def get_app_folder() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return str(Path(__file__).resolve().parents[1])

def get_settings_path() -> str:
    return os.path.join(get_app_folder(), SETTINGS_FILE)

def get_reports_folder() -> str:
    path = os.path.join(get_app_folder(), "reports_output")
    os.makedirs(path, exist_ok=True)
    return path

def get_temp_root() -> str:
    path = os.path.join(tempfile.gettempdir(), "X4D_Engineering_Explorer")
    os.makedirs(path, exist_ok=True)
    return path

def get_cache_folder() -> str:
    path = os.path.join(get_temp_root(), "PreviewCache")
    os.makedirs(path, exist_ok=True)
    return path

def get_cache_file(source_path: str, extension: str) -> str:
    key = hashlib.md5(source_path.lower().encode("utf-8")).hexdigest().upper()
    return os.path.join(get_cache_folder(), key + extension)

def get_logs_folder() -> str:
    path = os.path.join(get_temp_root(), "Logs")
    os.makedirs(path, exist_ok=True)
    return path

def get_oda_source_folder() -> str:
    return os.path.join(get_app_folder(), "tools", "ODA")

def get_oda_runtime_folder() -> str:
    path = os.path.join(get_temp_root(), "ODA")
    os.makedirs(path, exist_ok=True)
    return path

def get_oda_input_folder() -> str:
    path = os.path.join(get_temp_root(), "ODA", "Input")
    os.makedirs(path, exist_ok=True)
    return path

def get_oda_output_folder() -> str:
    path = os.path.join(get_temp_root(), "ODA", "Output")
    os.makedirs(path, exist_ok=True)
    return path
