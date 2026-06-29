import logging
import os
from datetime import datetime
from core.paths import get_logs_folder

def configure_logging() -> str:
    log_file = os.path.join(
        get_logs_folder(),
        f"x4d_engineering_explorer_{datetime.now().strftime('%Y%m%d')}.log"
    )

    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )

    logging.info("Logging initialized.")
    return log_file

def get_logger(name: str):
    return logging.getLogger(name)
