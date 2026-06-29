import json
import os
import re
import shutil
from copy import deepcopy
from datetime import datetime

from core.paths import get_app_folder

DEFAULT_PROJECT_NAME = "Default Project"

DEFAULT_PROJECT_DATA = {
    "project_info": {
        "name": DEFAULT_PROJECT_NAME,
        "project_number": "",
        "client": "",
        "description": "",
        "created_at": "",
        "updated_at": ""
    },
    "repositories": {},
    "saved_searches": {},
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


def safe_name(name):
    name = (name or DEFAULT_PROJECT_NAME).strip()
    name = re.sub(r'[<>:"/\\\\|?*]+', "_", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name or DEFAULT_PROJECT_NAME


def projects_root():
    root = os.path.join(get_app_folder(), "projects")
    os.makedirs(root, exist_ok=True)
    return root


def project_folder(project_name):
    folder = os.path.join(projects_root(), safe_name(project_name))
    os.makedirs(folder, exist_ok=True)
    return folder


def project_file(project_name):
    return os.path.join(project_folder(project_name), "project.json")


def deep_merge(defaults, loaded):
    result = deepcopy(defaults)
    if not isinstance(loaded, dict):
        return result

    for key, value in loaded.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def create_project(project_name):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    data = deepcopy(DEFAULT_PROJECT_DATA)
    data["project_info"]["name"] = project_name
    data["project_info"]["created_at"] = now
    data["project_info"]["updated_at"] = now
    save_project(project_name, data)
    return data


def load_project(project_name):
    path = project_file(project_name)
    if not os.path.exists(path):
        return create_project(project_name)

    try:
        with open(path, "r", encoding="utf-8") as f:
            return deep_merge(DEFAULT_PROJECT_DATA, json.load(f))
    except Exception:
        return create_project(project_name)


def save_project(project_name, data):
    project_name = project_name or DEFAULT_PROJECT_NAME
    data = deep_merge(DEFAULT_PROJECT_DATA, data or {})
    data["project_info"]["name"] = project_name
    data["project_info"]["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    path = project_file(project_name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


def list_projects():
    root = projects_root()
    names = []

    for item in os.listdir(root):
        folder = os.path.join(root, item)
        pf = os.path.join(folder, "project.json")
        if not os.path.isdir(folder) or not os.path.exists(pf):
            continue

        try:
            with open(pf, "r", encoding="utf-8") as f:
                data = json.load(f)
            name = data.get("project_info", {}).get("name", item)
            if name:
                names.append(name)
        except Exception:
            names.append(item)

    if DEFAULT_PROJECT_NAME not in names:
        if not os.path.exists(project_file(DEFAULT_PROJECT_NAME)):
            create_project(DEFAULT_PROJECT_NAME)
        names.append(DEFAULT_PROJECT_NAME)

    return sorted(set(names))


def delete_project(project_name):
    folder = project_folder(project_name)
    if os.path.exists(folder):
        shutil.rmtree(folder)


def rename_project(old_name, new_name):
    old_name = old_name or DEFAULT_PROJECT_NAME
    new_name = new_name or DEFAULT_PROJECT_NAME

    old_folder = project_folder(old_name)
    new_folder = os.path.join(projects_root(), safe_name(new_name))

    if os.path.abspath(old_folder) != os.path.abspath(new_folder):
        if os.path.exists(new_folder):
            raise ValueError(f"Project already exists: {new_name}")
        shutil.move(old_folder, new_folder)

    data = load_project(new_name)
    data["project_info"]["name"] = new_name
    save_project(new_name, data)
