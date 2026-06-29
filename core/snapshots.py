import hashlib, json, os
from datetime import datetime
from core.paths import get_app_folder
from core.client_store import project_folder

def get_snapshot_path(project_name="", client_name=""):
    if project_name and client_name:
        return os.path.join(project_folder(client_name, project_name), "scan_snapshots.json")
    return os.path.join(get_app_folder(), "scan_snapshots.json")

def load_snapshot_store(project_name="", client_name=""):
    path = get_snapshot_path(project_name, client_name)
    if not os.path.exists(path):
        return {"snapshots": {}}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            data.setdefault("snapshots", {})
            return data
    except Exception:
        return {"snapshots": {}}

def save_snapshot_store(data, project_name="", client_name=""):
    with open(get_snapshot_path(project_name, client_name), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

def make_scan_key(repository_name, saved_search_name=""):
    raw = f"{repository_name or 'Manual Repository'}::{saved_search_name or 'Manual Search'}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

def make_fingerprint(file_rows):
    lines = []
    for r in file_rows:
        lines.append("|".join([
            str(r.get("full_path", "")).lower(),
            str(r.get("size_mb", "")),
            str(r.get("date_modified", "")),
            str(r.get("extension", "")).lower(),
        ]))
    return hashlib.sha256("\\n".join(sorted(lines)).encode("utf-8", errors="ignore")).hexdigest()

def save_snapshot_if_changed(folder_set_name, saved_search_name, file_rows, total_size_mb, folders_count, project_name="", client_name=""):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    store = load_snapshot_store(project_name, client_name)
    key = make_scan_key(folder_set_name, saved_search_name)
    fingerprint = make_fingerprint(file_rows)
    entry = store.setdefault("snapshots", {}).setdefault(key, {
        "client": client_name, "project": project_name, "repository": folder_set_name,
        "saved_search": saved_search_name,
        "latest_fingerprint": "", "snapshot_count": 0, "checked_count": 0,
        "last_checked": "", "last_changed": "", "history": []
    })
    entry["client"] = client_name
    entry["project"] = project_name
    entry["repository"] = folder_set_name
    entry["saved_search"] = saved_search_name
    entry["last_checked"] = now
    entry["checked_count"] = int(entry.get("checked_count", 0)) + 1
    changed = fingerprint != entry.get("latest_fingerprint", "")
    if changed:
        rec = {
            "snapshot_id": f"SNP-{now.replace('-', '').replace(':', '').replace(' ', '-')}",
            "created_at": now,
            "fingerprint": fingerprint,
            "file_count": len(file_rows),
            "folder_count": folders_count,
            "total_size_mb": round(float(total_size_mb or 0), 2),
        }
        entry["latest_fingerprint"] = fingerprint
        entry["snapshot_count"] = int(entry.get("snapshot_count", 0)) + 1
        entry["last_changed"] = now
        entry.setdefault("history", []).append(rec)
    else:
        rec = entry.setdefault("history", [])[-1] if entry.get("history") else {"created_at": now}
    save_snapshot_store(store, project_name, client_name)
    return changed, rec
