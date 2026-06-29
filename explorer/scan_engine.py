import os
from datetime import datetime

def scan_locations(search_locations, selected_extensions, stop_callback=None, progress_callback=None):
    count = 0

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

                count += 1
                if progress_callback and count % 100 == 0:
                    progress_callback(count)

                yield (
                    search_location,
                    full_path,
                    file_name,
                    selected_extensions[ext],
                    ext,
                    size_mb,
                    modified
                )
