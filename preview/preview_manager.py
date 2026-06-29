import os
from typing import Dict, Any

from core.paths import get_cache_file
from converters.oda_converter import convert_dwg_to_dxf

def preview_text(file_path: str) -> Dict[str, Any]:
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        return {"type": "text", "content": f.read(100000)}

def preview_image(file_path: str) -> Dict[str, Any]:
    from PIL import Image
    cache = get_cache_file(file_path, ".png")
    img = Image.open(file_path)
    img.thumbnail((1200, 900))
    img.save(cache)
    return {"type": "image", "path": cache}

def preview_pdf(file_path: str) -> Dict[str, Any]:
    import fitz
    cache = get_cache_file(file_path, ".png")
    doc = fitz.open(file_path)
    page = doc.load_page(0)
    pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
    pix.save(cache)
    doc.close()
    return {"type": "image", "path": cache}

def preview_svg(file_path: str) -> Dict[str, Any]:
    import fitz
    cache = get_cache_file(file_path, ".png")
    doc = fitz.open(file_path)
    page = doc.load_page(0)
    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
    pix.save(cache)
    doc.close()
    return {"type": "image", "path": cache}

def preview_dxf(file_path: str) -> Dict[str, Any]:
    import ezdxf
    from ezdxf.addons.drawing import matplotlib as ezdxf_matplotlib
    cache = get_cache_file(file_path, ".png")
    doc = ezdxf.readfile(file_path)
    msp = doc.modelspace()
    ezdxf_matplotlib.qsave(msp, cache)
    return {"type": "image", "path": cache}

def preview_file(file_path: str) -> Dict[str, Any]:
    ext = os.path.splitext(file_path)[1].lower()

    if ext in [".txt", ".log", ".xml", ".json", ".csv", ".ini", ".py", ".ps1", ".sql", ".bat", ".cmd"]:
        return preview_text(file_path)

    if ext in [".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".tif", ".tiff"]:
        return preview_image(file_path)

    if ext == ".pdf":
        return preview_pdf(file_path)

    if ext == ".svg":
        return preview_svg(file_path)

    if ext == ".dxf":
        return preview_dxf(file_path)

    if ext == ".dwg":
        dxf_path = convert_dwg_to_dxf(file_path)
        return preview_dxf(dxf_path)

    return {
        "type": "text",
        "content": f"No embedded preview available yet for:\n{file_path}"
    }
