import json
import os
import re
import shutil
from copy import deepcopy
from datetime import datetime

from core.paths import get_app_folder

DEFAULT_CLIENT_NAME = "Default Client"
DEFAULT_PROJECT_NAME = "Default Project"

DEFAULT_PROJECT_DATA = {
    "project_info": {
        "client": DEFAULT_CLIENT_NAME,
        "name": DEFAULT_PROJECT_NAME,
        "project_number": "",
        "description": "",
        "created_at": "",
        "updated_at": ""
    },
    "repositories": {},
    "naming_rules": [],
    "variables": {
        "Disciplines": {},
        "DocumentTypes": {},
        "RevisionTypes": {},
        "RevisionNumberToType": {},
        "Areas": {},
        "Units": {},
        "Systems": {}
    },
    "metadata_overrides": {
        "file_overrides": {},
        "document_overrides": {},
        "pattern_overrides": {}
    },
    "snapshots": {}
}

DEFAULT_CLIENT_DATA = {
    "client_info": {
        "name": DEFAULT_CLIENT_NAME,
        "created_at": "",
        "updated_at": ""
    }
}


def safe_name(name):
    name = (name or "").strip() or "Default"
    name = re.sub(r'[<>:"/\\\\|?*]+', "_", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name or "Default"


def clients_root():
    root = os.path.join(get_app_folder(), "clients")
    os.makedirs(root, exist_ok=True)
    return root


def client_folder(client_name):
    folder = os.path.join(clients_root(), safe_name(client_name or DEFAULT_CLIENT_NAME))
    os.makedirs(folder, exist_ok=True)
    return folder


def client_file(client_name):
    return os.path.join(client_folder(client_name), "client.json")


def projects_folder(client_name):
    folder = os.path.join(client_folder(client_name), "projects")
    os.makedirs(folder, exist_ok=True)
    return folder


def project_folder(client_name, project_name):
    folder = os.path.join(projects_folder(client_name), safe_name(project_name or DEFAULT_PROJECT_NAME))
    os.makedirs(folder, exist_ok=True)
    return folder


def project_file(client_name, project_name):
    return os.path.join(project_folder(client_name, project_name), "project.json")


def deep_merge(defaults, loaded):
    result = deepcopy(defaults)
    if not isinstance(loaded, dict):
        return result
    for k, v in loaded.items():
        if isinstance(v, dict) and isinstance(result.get(k), dict):
            result[k] = deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def create_client(client_name):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data = deepcopy(DEFAULT_CLIENT_DATA)
    data["client_info"]["name"] = client_name
    data["client_info"]["created_at"] = now
    data["client_info"]["updated_at"] = now
    save_client(client_name, data)
    if not list_projects(client_name):
        create_project(client_name, DEFAULT_PROJECT_NAME)
    return data


def load_client(client_name):
    path = client_file(client_name)
    if not os.path.exists(path):
        return create_client(client_name)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return deep_merge(DEFAULT_CLIENT_DATA, json.load(f))
    except Exception:
        return create_client(client_name)


def save_client(client_name, data):
    data = deep_merge(DEFAULT_CLIENT_DATA, data or {})
    data["client_info"]["name"] = client_name
    data["client_info"]["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(client_file(client_name), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


def list_clients():
    migrate_old_projects_if_needed()
    root = clients_root()
    names = []
    for item in os.listdir(root):
        cf = os.path.join(root, item, "client.json")
        if os.path.exists(cf):
            try:
                with open(cf, "r", encoding="utf-8") as f:
                    names.append(json.load(f).get("client_info", {}).get("name", item))
            except Exception:
                names.append(item)
    if DEFAULT_CLIENT_NAME not in names:
        create_client(DEFAULT_CLIENT_NAME)
        names.append(DEFAULT_CLIENT_NAME)
    return sorted(set(names))


def delete_client(client_name):
    folder = client_folder(client_name)
    if os.path.exists(folder):
        shutil.rmtree(folder)


def rename_client(old_name, new_name):
    old_folder = client_folder(old_name)
    new_folder = os.path.join(clients_root(), safe_name(new_name))
    if os.path.abspath(old_folder) != os.path.abspath(new_folder):
        if os.path.exists(new_folder):
            raise ValueError(f"Client already exists: {new_name}")
        shutil.move(old_folder, new_folder)
    data = load_client(new_name)
    data["client_info"]["name"] = new_name
    save_client(new_name, data)


def create_project(client_name, project_name):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data = deepcopy(DEFAULT_PROJECT_DATA)
    data["project_info"]["client"] = client_name
    data["project_info"]["name"] = project_name
    data["project_info"]["created_at"] = now
    data["project_info"]["updated_at"] = now
    save_project(client_name, project_name, data)
    return data


def load_project(client_name, project_name):
    path = project_file(client_name, project_name)
    if not os.path.exists(path):
        return create_project(client_name, project_name)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = deep_merge(DEFAULT_PROJECT_DATA, json.load(f))
            data["project_info"]["client"] = client_name
            data["project_info"]["name"] = project_name
            return data
    except Exception:
        return create_project(client_name, project_name)


def save_project(client_name, project_name, data):
    data = deep_merge(DEFAULT_PROJECT_DATA, data or {})
    data["project_info"]["client"] = client_name
    data["project_info"]["name"] = project_name
    data["project_info"]["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(project_file(client_name, project_name), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


def list_projects(client_name):
    folder = projects_folder(client_name)
    names = []
    for item in os.listdir(folder):
        pf = os.path.join(folder, item, "project.json")
        if os.path.exists(pf):
            try:
                with open(pf, "r", encoding="utf-8") as f:
                    names.append(json.load(f).get("project_info", {}).get("name", item))
            except Exception:
                names.append(item)
    return sorted(set(names))


def delete_project(client_name, project_name):
    folder = project_folder(client_name, project_name)
    if os.path.exists(folder):
        shutil.rmtree(folder)


def rename_project(client_name, old_name, new_name):
    old_folder = project_folder(client_name, old_name)
    new_folder = os.path.join(projects_folder(client_name), safe_name(new_name))
    if os.path.abspath(old_folder) != os.path.abspath(new_folder):
        if os.path.exists(new_folder):
            raise ValueError(f"Project already exists: {new_name}")
        shutil.move(old_folder, new_folder)
    data = load_project(client_name, new_name)
    data["project_info"]["name"] = new_name
    data["project_info"]["client"] = client_name
    save_project(client_name, new_name, data)


def migrate_old_projects_if_needed():
    """
    One-time compatibility migration:
    old structure: projects/<Project>/project.json
    new structure: clients/Default Client/projects/<Project>/project.json

    It does not delete old project folders.
    """
    old_root = os.path.join(get_app_folder(), "projects")
    marker = os.path.join(clients_root(), "_old_projects_migrated.txt")
    if os.path.exists(marker):
        return
    if not os.path.exists(old_root):
        with open(marker, "w", encoding="utf-8") as f:
            f.write("No old projects folder found.")
        return

    create_client(DEFAULT_CLIENT_NAME)
    migrated = []

    for item in os.listdir(old_root):
        old_pf = os.path.join(old_root, item, "project.json")
        if not os.path.exists(old_pf):
            continue
        try:
            with open(old_pf, "r", encoding="utf-8") as f:
                data = json.load(f)
            project_name = data.get("project_info", {}).get("name", item)
            data = deep_merge(DEFAULT_PROJECT_DATA, data)
            # Old "repositories" were actually Projects; old "saved_searches" are now Repositories.
            if "saved_searches" in data and "repositories" not in data:
                data["repositories"] = data.get("saved_searches", {})
            elif "saved_searches" in data:
                # Prefer old saved_searches as the new repository/search grouping while keeping existing repositories ignored.
                data["repositories"] = data.get("saved_searches", data.get("repositories", {}))
            save_project(DEFAULT_CLIENT_NAME, project_name, data)
            migrated.append(project_name)
        except Exception:
            pass

    with open(marker, "w", encoding="utf-8") as f:
        f.write("Migrated old projects to clients/Default Client/projects/\\n")
        f.write("\\n".join(migrated))
