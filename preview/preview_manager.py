import os
from typing import Any, Dict

from core.paths import get_cache_file
from converters.oda_converter import convert_dwg_to_dxf


TEXT_EXTENSIONS = {
    ".txt", ".log", ".xml", ".json", ".csv", ".ini", ".py", ".ps1",
    ".sql", ".bat", ".cmd", ".yaml", ".yml", ".html", ".css", ".js"
}

IMAGE_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".tif", ".tiff"
}


def preview_text(file_path: str) -> Dict[str, Any]:
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read(150000)

    return {
        "type": "text",
        "title": os.path.basename(file_path),
        "content": content
    }


def preview_image(file_path: str) -> Dict[str, Any]:
    from PIL import Image

    cache = get_cache_file(file_path, ".png")

    img = Image.open(file_path)
    img.thumbnail((1600, 1200))
    img.save(cache)

    return {
        "type": "image",
        "title": os.path.basename(file_path),
        "path": cache
    }


def preview_pdf(file_path: str) -> Dict[str, Any]:
    import fitz

    cache = get_cache_file(file_path, ".png")

    doc = fitz.open(file_path)
    page = doc.load_page(0)
    pix = page.get_pixmap(matrix=fitz.Matrix(1.7, 1.7), alpha=False)
    pix.save(cache)
    page_count = doc.page_count
    doc.close()

    return {
        "type": "image",
        "title": os.path.basename(file_path),
        "path": cache,
        "note": f"PDF first page preview. Total pages: {page_count}"
    }


def preview_svg(file_path: str) -> Dict[str, Any]:
    import fitz

    cache = get_cache_file(file_path, ".png")

    doc = fitz.open(file_path)
    page = doc.load_page(0)
    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
    pix.save(cache)
    doc.close()

    return {
        "type": "image",
        "title": os.path.basename(file_path),
        "path": cache,
        "note": "SVG rendered preview."
    }


def preview_dxf(file_path: str) -> Dict[str, Any]:
    import ezdxf
    from ezdxf.addons.drawing import matplotlib as ezdxf_matplotlib

    cache = get_cache_file(file_path, ".png")

    doc = ezdxf.readfile(file_path)
    msp = doc.modelspace()
    ezdxf_matplotlib.qsave(msp, cache)

    return {
        "type": "image",
        "title": os.path.basename(file_path),
        "path": cache,
        "note": "DXF rendered preview."
    }


def preview_dwg(file_path: str) -> Dict[str, Any]:
    dxf_path = convert_dwg_to_dxf(file_path)
    result = preview_dxf(dxf_path)
    result["note"] = f"DWG converted to DXF in temp cache, then rendered.\nCached DXF: {dxf_path}"
    return result


def preview_file(file_path: str) -> Dict[str, Any]:
    if not os.path.exists(file_path):
        return {
            "type": "text",
            "title": "File not found",
            "content": f"File not found:\n{file_path}"
        }

    ext = os.path.splitext(file_path)[1].lower()

    if ext in TEXT_EXTENSIONS:
        return preview_text(file_path)

    if ext in IMAGE_EXTENSIONS:
        return preview_image(file_path)

    if ext == ".pdf":
        return preview_pdf(file_path)

    if ext == ".svg":
        return preview_svg(file_path)

    if ext == ".dxf":
        return preview_dxf(file_path)

    if ext == ".dwg":
        return preview_dwg(file_path)

    return {
        "type": "text",
        "title": os.path.basename(file_path),
        "content": (
            f"No embedded preview is available yet for this file type.\n\n"
            f"File:\n{file_path}\n\n"
            f"Use 'Open Selected in Native App' if needed."
        )
    }
