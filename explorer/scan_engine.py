import os
from datetime import datetime
from typing import Dict, Iterable, List, Tuple

FileRow = Tuple[str, str, str, str, str, float, str]

def scan_locations(
    search_locations: Iterable[str],
    selected_extensions: Dict[str, str],
    stop_callback=None
) -> Iterable[FileRow]:
    for search_location in search_locations:
        if stop_callback and stop_callback():
            return

        if not os.path.exists(search_location):
            continue

        for root, dirs, files in os.walk(search_location):
            if stop_callback and stop_callback():
                return

            for file_name in files:
                if stop_callback and stop_callback():
                    return

                ext = os.path.splitext(file_name)[1].lower()
                if ext not in selected_extensions:
                    continue

                full_path = os.path.join(root, file_name)

                try:
                    size_mb = round(os.path.getsize(full_path) / (1024 * 1024), 2)
                    modified = datetime.fromtimestamp(
                        os.path.getmtime(full_path)
                    ).strftime("%Y-%m-%d %H:%M")
                except Exception:
                    size_mb = 0
                    modified = "Unavailable"

                yield (
                    search_location,
                    full_path,
                    file_name,
                    selected_extensions[ext],
                    ext,
                    size_mb,
                    modified
                )
