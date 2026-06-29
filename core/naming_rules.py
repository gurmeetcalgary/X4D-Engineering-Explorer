import os
import re
from datetime import datetime
from typing import Dict, List, Tuple, Optional


DEFAULT_SAMPLE_FILES = [
    "5921-100-MEC-GA-12345-A.pdf",
    "5921-200-PIP-PID-01234-B.pdf",
    "5921-300-ELE-ISO-56789-0.pdf",
    "5921-100-MEC-MTO-00012-1.xlsx",
    "5921-400-INS-DTL-98765-C.dwg",
    "5921-500-STR-GA-54321-A.pdf",
    "5921-600-ARC-DRW-11111-B.pdf",
    "OLD-100-MEC-GA-12345-A.pdf",
    "5921-100-MEC-GA-12345.pdf",
    "5921-100-MEC-GA-12345-AB.pdf",
]


DEFAULT_RULE = {
    "name": "X4D Standard Drawing",
    "description": "Standard X4D Engineering Document Naming Convention",
    "enabled": True,
    "priority": 1,
    "ignore_case": True,
    "multiline": False,
    "pattern": r"^(?P<ProjectNo>\d{4})-(?P<Area>\d{3})-(?P<Discipline>[A-Z]{2,3})-(?P<DocumentType>[A-Z]{2,5})-(?P<DocumentNumber>\d{4,6})(?:-(?P<Revision>[A-Z0-9]+))?\.[A-Za-z0-9]+$",
    "example": "5921-100-MEC-GA-12345-A.pdf",
    "variables": [
        {"name": "ProjectNo", "description": "Project Number", "type": "Numeric", "required": True, "allowed": r"^\d{4}$", "default": ""},
        {"name": "Area", "description": "Area / Location", "type": "Numeric", "required": True, "allowed": "100,200,300,400,500,600", "default": ""},
        {"name": "Discipline", "description": "Discipline Code", "type": "Text", "required": True, "allowed": "CIV,MEC,PIP,ELE,INS,STR,ARC,ENV", "default": ""},
        {"name": "DocumentType", "description": "Document Type Code", "type": "Text", "required": True, "allowed": "GA,PID,ISO,MTO,DTL,SPEC,DRW,RPT", "default": ""},
        {"name": "DocumentNumber", "description": "Document Number", "type": "Numeric", "required": True, "allowed": r"^\d{4,6}$", "default": ""},
        {"name": "Revision", "description": "Revision", "type": "Text", "required": False, "allowed": r"^[A-Z0-9-]+$", "default": ""},
    ],
}

DEFAULT_VARIABLES = {
    "Disciplines": {
        "CIV": "Civil",
        "MEC": "Mechanical",
        "PIP": "Piping",
        "ELE": "Electrical",
        "INS": "Instrumentation",
        "STR": "Structural",
        "ARC": "Architectural",
        "ENV": "Environmental",
    },
    "DocumentTypes": {
        "GA": "General Arrangement",
        "PID": "P&ID",
        "ISO": "Isometric",
        "MTO": "Material Take-Off",
        "DTL": "Detail Drawing",
        "SPEC": "Specification",
        "DRW": "Drawing",
        "RPT": "Report",
    },
    "RevisionTypes": {
        "IFR": "Issued For Review",
        "IFA": "Issued For Approval",
        "IFC": "Issued For Construction",
        "IFT": "Issued For Tender",
        "IFI": "Issued For Information",
        "AB": "As Built",
        "WIP": "Work In Progress",
        "DATE": "Date Based Revision",
    },
    "RevisionNumberToType": {
        "A": "IFR",
        "B": "IFR",
        "C": "IFA",
        "0": "IFC",
        "1": "IFC",
        "2": "IFC",
        "AB": "AB",
    },
    "Areas": {},
    "Units": {},
    "Systems": {},
}


METADATA_COLUMNS = [
    "Rule Matched",
    "Metadata Status",
    "ProjectNo",
    "Area",
    "Unit",
    "Discipline",
    "Discipline Description",
    "DocumentType",
    "Document Type Description",
    "DocumentNumber",
    "Revision",
    "Revision Type",
    "Revision Type Description",
    "Revision Source",
]


def ensure_default_naming_data(project_data: Dict) -> Dict:
    project_data.setdefault("naming_rules", [])
    project_data.setdefault("variables", {})
    for key, value in DEFAULT_VARIABLES.items():
        project_data["variables"].setdefault(key, value.copy() if isinstance(value, dict) else value)

    if not project_data["naming_rules"]:
        project_data["naming_rules"].append(DEFAULT_RULE.copy())

    project_data.setdefault("metadata_overrides", {})
    project_data["metadata_overrides"].setdefault("file_overrides", {})
    project_data["metadata_overrides"].setdefault("document_overrides", {})
    project_data["metadata_overrides"].setdefault("pattern_overrides", {})
    return project_data


def compile_rule(rule: Dict):
    flags = 0
    if rule.get("ignore_case", True):
        flags |= re.IGNORECASE
    if rule.get("multiline", False):
        flags |= re.MULTILINE
    return re.compile(rule.get("pattern", ""), flags)


def validate_value(value: str, variable: Dict) -> Tuple[bool, str]:
    value = value or ""
    if variable.get("required") and not value:
        return False, "Required value missing"

    allowed = (variable.get("allowed") or "").strip()
    if not allowed or not value:
        return True, ""

    # Comma-separated allowed list.
    if "," in allowed and not allowed.startswith("^"):
        values = [x.strip().upper() for x in allowed.split(",") if x.strip()]
        if value.upper() not in values:
            return False, f"Value not in allowed list: {allowed}"
        return True, ""

    # Regex pattern.
    try:
        if not re.match(allowed, value):
            return False, f"Value does not match pattern: {allowed}"
    except Exception:
        return True, ""

    return True, ""


def derive_revision(filename: str, metadata: Dict, full_path: str = "") -> Dict:
    revision = metadata.get("Revision", "") or ""
    source = "Filename" if revision else ""

    if not revision and full_path and os.path.exists(full_path):
        try:
            modified = datetime.fromtimestamp(os.path.getmtime(full_path))
            revision = modified.strftime("%Y%m%d")
            source = "Last Modified Date"
        except Exception:
            pass

    if not revision:
        revision = ""
        source = "Blank"

    metadata["Revision"] = revision
    metadata["Revision Source"] = source
    return metadata


def apply_lookups(metadata: Dict, variables: Dict) -> Dict:
    discipline = metadata.get("Discipline", "")
    doc_type = metadata.get("DocumentType", "")
    revision = metadata.get("Revision", "")

    metadata["Discipline Description"] = variables.get("Disciplines", {}).get(discipline.upper(), "")
    metadata["Document Type Description"] = variables.get("DocumentTypes", {}).get(doc_type.upper(), "")

    rev_type = metadata.get("Revision Type", "")
    if not rev_type and revision:
        rev_type = variables.get("RevisionNumberToType", {}).get(revision.upper(), "")

    if not rev_type and metadata.get("Revision Source") == "Last Modified Date":
        rev_type = "DATE"

    metadata["Revision Type"] = rev_type
    metadata["Revision Type Description"] = variables.get("RevisionTypes", {}).get(rev_type.upper(), "")

    return metadata


def apply_overrides(metadata: Dict, project_data: Dict, filename: str, full_path: str = "") -> Dict:
    overrides = project_data.get("metadata_overrides", {})
    file_overrides = overrides.get("file_overrides", {})
    document_overrides = overrides.get("document_overrides", {})

    # Document override applies by DocumentNumber.
    doc_no = metadata.get("DocumentNumber", "")
    if doc_no and doc_no in document_overrides:
        metadata.update(document_overrides[doc_no])
        metadata["Metadata Status"] = "Document Override Applied"

    # File override applies by full path first, then filename.
    for key in [full_path, filename]:
        if key and key in file_overrides:
            metadata.update(file_overrides[key])
            metadata["Metadata Status"] = "File Override Applied"

    return metadata


def match_file(filename: str, full_path: str, project_data: Dict) -> Dict:
    ensure_default_naming_data(project_data)
    variables = project_data.get("variables", {})
    rules = sorted(project_data.get("naming_rules", []), key=lambda r: int(r.get("priority", 999)))

    base_metadata = {col: "" for col in METADATA_COLUMNS}
    base_metadata["Rule Matched"] = "None"
    base_metadata["Metadata Status"] = "Unmatched"

    for rule in rules:
        if not rule.get("enabled", True):
            continue

        try:
            regex = compile_rule(rule)
            match = regex.match(filename)
        except Exception as exc:
            continue

        if not match:
            continue

        metadata = {col: "" for col in METADATA_COLUMNS}
        metadata.update({k: (v or "") for k, v in match.groupdict().items()})
        metadata["Rule Matched"] = rule.get("name", "")
        metadata["Metadata Status"] = "Extracted"

        warnings = []
        variable_map = {v.get("name"): v for v in rule.get("variables", [])}
        for name, var in variable_map.items():
            ok, msg = validate_value(metadata.get(name, ""), var)
            if not ok:
                warnings.append(f"{name}: {msg}")

        metadata = derive_revision(filename, metadata, full_path)
        metadata = apply_lookups(metadata, variables)
        metadata = apply_overrides(metadata, project_data, filename, full_path)

        if warnings and metadata["Metadata Status"] == "Extracted":
            metadata["Metadata Status"] = "Warning: " + "; ".join(warnings)

        return metadata

    return base_metadata


def test_rule_against_files(rule: Dict, files: List[str], project_data: Dict) -> List[Dict]:
    temp_project = dict(project_data)
    temp_project["naming_rules"] = [rule]
    results = []
    for idx, filename in enumerate(files, start=1):
        md = match_file(filename, filename, temp_project)
        row = {"#": idx, "File Name": filename, "Matched": "Yes" if md.get("Rule Matched") != "None" else "No"}
        row.update(md)
        results.append(row)
    return results
