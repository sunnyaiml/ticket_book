import logging
import os
from datetime import datetime

LOGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
os.makedirs(LOGS_DIR, exist_ok=True)

_gui_log_callback = None


def set_gui_callback(callback):
    global _gui_log_callback
    _gui_log_callback = callback


logger = logging.getLogger("irctc-fast")
logger.setLevel(logging.INFO)

date_str = datetime.now().strftime("%Y-%m-%d")
fh = logging.FileHandler(
    os.path.join(LOGS_DIR, f"bot-{date_str}.log"), encoding="utf-8"
)
fh.setFormatter(
    logging.Formatter("[%(asctime)s] %(levelname)-5s %(message)s", datefmt="%H:%M:%S")
)
logger.addHandler(fh)

ch = logging.StreamHandler()
ch.setFormatter(
    logging.Formatter("[%(asctime)s] %(levelname)s %(message)s", datefmt="%H:%M:%S")
)
logger.addHandler(ch)


def log_phase_start(phase_name):
    msg = f"{'=' * 50}"
    logger.info(msg)
    if _gui_log_callback:
        _gui_log_callback(msg, "phase")
    msg2 = f"STARTING: {phase_name}"
    logger.info(msg2)
    if _gui_log_callback:
        _gui_log_callback(msg2, "phase")


def log_phase_end(phase_name, status):
    msg = f"COMPLETED: {phase_name} [{status}]"
    logger.info(msg)
    if _gui_log_callback:
        _gui_log_callback(msg, "success")


def log_action(action, details=None):
    extra = f" {details}" if details else ""
    msg = f"{action}{extra}"
    logger.info(msg)
    if _gui_log_callback:
        _gui_log_callback(msg, "info")


def log_error(message, error=None):
    err_msg = f" {error}" if error else ""
    msg = f"{message}{err_msg}"
    logger.error(msg)
    if _gui_log_callback:
        _gui_log_callback(msg, "error")


def log_warn(message, details=None):
    extra = f" {details}" if details else ""
    msg = f"{message}{extra}"
    logger.warning(msg)
    if _gui_log_callback:
        _gui_log_callback(msg, "info")
