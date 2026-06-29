import os
import shutil
import subprocess
from core.paths import (
    get_oda_runtime_folder,
    get_oda_input_folder,
    get_oda_output_folder,
    get_cache_file,
)

def get_oda_exe():
    candidates = [
        os.path.join(get_oda_runtime_folder(), "ODAFileConverter.exe"),
        os.path.join(get_oda_runtime_folder(), "ODAFileConverter", "ODAFileConverter.exe"),
    ]

    for path in candidates:
        if os.path.exists(path):
            return path

    return None

def clear_folder(folder):
    for item in os.listdir(folder):
        path = os.path.join(folder, item)
        try:
            if os.path.isdir(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
        except Exception:
            pass

def convert_dwg_to_dxf(dwg_path: str) -> str:
    oda_exe = get_oda_exe()
    if not oda_exe:
        raise FileNotFoundError(
            "ODAFileConverter.exe not found. Place the full ODA runtime under tools\\ODA."
        )

    input_folder = get_oda_input_folder()
    output_folder = get_oda_output_folder()

    clear_folder(input_folder)
    clear_folder(output_folder)

    temp_dwg = os.path.join(input_folder, os.path.basename(dwg_path))
    shutil.copy2(dwg_path, temp_dwg)

    subprocess.run(
        [
            oda_exe,
            input_folder,
            output_folder,
            "ACAD2018",
            "DXF",
            "0",
            "1"
        ],
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW
    )

    base = os.path.splitext(os.path.basename(dwg_path))[0]
    output_dxf = os.path.join(output_folder, base + ".dxf")

    if not os.path.exists(output_dxf):
        raise FileNotFoundError("DXF output was not created by ODA File Converter.")

    cached_dxf = get_cache_file(dwg_path, ".dxf")
    shutil.copy2(output_dxf, cached_dxf)
    return cached_dxf
