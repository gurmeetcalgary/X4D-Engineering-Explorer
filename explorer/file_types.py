FILE_GROUPS = {
    "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic", ".svg"],
    "Videos": [".mp4", ".mov", ".avi", ".mkv", ".wmv", ".flv", ".webm", ".m4v", ".mpeg", ".mpg"],
    "Audio": [".mp3", ".wav", ".aac", ".flac", ".m4a", ".wma"],
    "CAD / BIM": [".dwg", ".dxf", ".dgn", ".rvt", ".rfa", ".nwd", ".nwc", ".ifc", ".step", ".stp", ".iges", ".igs"],
    "PDF": [".pdf"],
    "Office": [".doc", ".docx", ".xls", ".xlsx", ".xlsm", ".ppt", ".pptx", ".msg", ".eml", ".one"],
    "Text / Data": [".txt", ".csv", ".log", ".xml", ".json", ".yaml", ".yml", ".ini"],
    "Scripts / Code": [".py", ".ps1", ".bat", ".cmd", ".sql", ".vbs", ".js", ".html", ".css", ".cs", ".vb"],
    "Archives": [".zip", ".rar", ".7z", ".tar", ".gz"],
    "Database": [".mdb", ".accdb", ".db", ".sqlite", ".bak"],
}

def parse_custom_extensions(raw_text: str):
    custom_exts = {}
    if not raw_text:
        return custom_exts

    for item in raw_text.split(","):
        ext = item.strip().lower()
        if not ext:
            continue
        if not ext.startswith("."):
            ext = "." + ext
        custom_exts[ext] = "Custom"

    return custom_exts

def get_selected_extensions(file_group_settings, custom_extensions):
    selected = {}

    for group_name, extensions in FILE_GROUPS.items():
        if file_group_settings.get(group_name, True):
            for ext in extensions:
                selected[ext] = group_name

    selected.update(parse_custom_extensions(custom_extensions))
    return selected
