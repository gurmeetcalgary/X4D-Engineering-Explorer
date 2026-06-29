import json
import os
from core.paths import get_app_folder

DEFAULT_FILE_EXTENSIONS = {
    "Engineering": {
        "DWG": [".dwg"],
        "DXF": [".dxf"],
        "DGN": [".dgn"],
        "NWD": [".nwd"],
        "NWC": [".nwc"],
        "RVT": [".rvt"],
        "RFA": [".rfa"],
        "IFC": [".ifc"],
        "STEP": [".step", ".stp"],
        "IGES": [".iges", ".igs"],
        "PCF": [".pcf"],
        "RVM": [".rvm"]
    },
    "Documents": {
        "PDF": [".pdf"],
        "DOC": [".doc"],
        "DOCX": [".docx"],
        "XLS": [".xls"],
        "XLSX": [".xlsx"],
        "XLSM": [".xlsm"],
        "PPT": [".ppt"],
        "PPTX": [".pptx"],
        "MSG": [".msg"],
        "EML": [".eml"],
        "ONE": [".one"]
    },
    "Images": {
        "JPG": [".jpg", ".jpeg"],
        "PNG": [".png"],
        "TIFF": [".tif", ".tiff"],
        "BMP": [".bmp"],
        "GIF": [".gif"],
        "WEBP": [".webp"],
        "HEIC": [".heic"],
        "SVG": [".svg"]
    },
    "Videos": {
        "MP4": [".mp4"],
        "MOV": [".mov"],
        "AVI": [".avi"],
        "MKV": [".mkv"],
        "WMV": [".wmv"],
        "WEBM": [".webm"],
        "M4V": [".m4v"],
        "MPEG": [".mpeg", ".mpg"]
    },
    "Audio": {
        "MP3": [".mp3"],
        "WAV": [".wav"],
        "AAC": [".aac"],
        "FLAC": [".flac"],
        "M4A": [".m4a"],
        "WMA": [".wma"]
    },
    "Text / Data": {
        "TXT": [".txt"],
        "CSV": [".csv"],
        "LOG": [".log"],
        "XML": [".xml"],
        "JSON": [".json"],
        "YAML": [".yaml", ".yml"],
        "INI": [".ini"]
    },
    "Scripts / Code": {
        "PY": [".py"],
        "PS1": [".ps1"],
        "BAT": [".bat"],
        "CMD": [".cmd"],
        "SQL": [".sql"],
        "VBS": [".vbs"],
        "JS": [".js"],
        "HTML": [".html"],
        "CSS": [".css"],
        "CS": [".cs"],
        "VB": [".vb"]
    },
    "Archives": {
        "ZIP": [".zip"],
        "RAR": [".rar"],
        "7Z": [".7z"],
        "TAR": [".tar"],
        "GZ": [".gz"]
    },
    "Database": {
        "MDB": [".mdb"],
        "ACCDB": [".accdb"],
        "DB": [".db"],
        "SQLITE": [".sqlite"],
        "BAK": [".bak"]
    },
    "GIS / Mapping": {
        "SHP": [".shp"],
        "KML": [".kml"],
        "KMZ": [".kmz"],
        "GEOJSON": [".geojson"]
    },
    "Other": {
        "No Extension": [""]
    }
}

DEFAULT_PRESETS = {
    "None": [],
    "Engineering Documents": ["DWG", "DXF", "PDF", "DOC", "DOCX", "XLS", "XLSX", "XLSM", "PPT", "PPTX"],
    "Engineering Drawings": ["DWG", "DXF"],
    "Engineering Models": ["DGN", "NWD", "NWC", "RVT", "RFA", "IFC", "STEP", "IGES", "PCF", "RVM"],
    "Engineering Package": ["DWG", "DXF", "PDF", "DOCX", "XLSX", "PPTX", "NWD", "NWC", "IFC"],
    "Digital Twin": ["DWG", "DXF", "PDF", "DOCX", "XLSX", "CSV", "XML", "JSON", "NWD", "NWC", "IFC", "MDB", "ACCDB", "DB", "SQLITE"],
    "Office Package": ["DOC", "DOCX", "XLS", "XLSX", "XLSM", "PPT", "PPTX", "MSG", "EML"],
    "Media": ["JPG", "PNG", "TIFF", "SVG", "MP4", "MOV", "AVI"],
    "Data Files": ["TXT", "CSV", "LOG", "XML", "JSON", "YAML", "INI"],
    "Everything": "__ALL__",
    "Custom": []
}

def _load_json_config(file_name, default_value):
    path = os.path.join(get_app_folder(), "config", file_name)
    if not os.path.exists(path):
        return default_value

    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default_value

def load_file_extensions():
    return _load_json_config("file_extensions.json", DEFAULT_FILE_EXTENSIONS)

def load_presets():
    return _load_json_config("presets.json", DEFAULT_PRESETS)

def flatten_extension_definitions(extension_definitions=None):
    extension_definitions = extension_definitions or load_file_extensions()
    flattened = {}

    for category, items in extension_definitions.items():
        for label, extensions in items.items():
            flattened[label] = {
                "category": category,
                "extensions": extensions
            }

    return flattened

def parse_custom_extensions(raw_text: str):
    custom_exts = {}
    if not raw_text:
        return custom_exts

    for item in raw_text.split(","):
        ext = item.strip().lower()
        if not ext:
            continue

        if ext in ["blank", "(blank)", "none", "no extension", "<blank>"]:
            ext = ""

        if ext and not ext.startswith("."):
            ext = "." + ext

        custom_exts[ext] = "Custom"

    return custom_exts

def get_preset_labels(preset_name, presets=None, all_labels=None):
    presets = presets or load_presets()
    preset_value = presets.get(preset_name, [])

    if preset_value == "__ALL__":
        return list(all_labels or flatten_extension_definitions().keys())

    return list(preset_value)

def get_selected_extensions(selected_labels, custom_extensions, extension_definitions=None):
    flattened = flatten_extension_definitions(extension_definitions)
    selected = {}

    for label in selected_labels:
        info = flattened.get(label)
        if not info:
            continue

        for ext in info["extensions"]:
            selected[ext.lower()] = label

    selected.update(parse_custom_extensions(custom_extensions))
    return selected
