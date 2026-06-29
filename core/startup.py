import os
import shutil
from core.paths import (
    get_temp_root,
    get_cache_folder,
    get_reports_folder,
    get_oda_source_folder,
    get_oda_runtime_folder,
    get_oda_input_folder,
    get_oda_output_folder,
)
from core.logger import configure_logging, get_logger

def initialize_application() -> None:
    configure_logging()
    logger = get_logger(__name__)

    os.makedirs(get_temp_root(), exist_ok=True)
    os.makedirs(get_cache_folder(), exist_ok=True)
    os.makedirs(get_reports_folder(), exist_ok=True)
    os.makedirs(get_oda_input_folder(), exist_ok=True)
    os.makedirs(get_oda_output_folder(), exist_ok=True)

    source_oda = get_oda_source_folder()
    runtime_oda = get_oda_runtime_folder()

    if os.path.exists(source_oda):
        for item in os.listdir(source_oda):
            src = os.path.join(source_oda, item)
            dst = os.path.join(runtime_oda, item)

            try:
                if os.path.isdir(src):
                    if not os.path.exists(dst):
                        shutil.copytree(src, dst)
                else:
                    if not os.path.exists(dst):
                        shutil.copy2(src, dst)
            except Exception as exc:
                logger.exception("Failed copying ODA runtime item: %s", src)

    logger.info("Application initialized.")
