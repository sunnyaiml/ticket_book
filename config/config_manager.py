import json
import os
from config.constants import get_class_full_name

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "booking_config.json")


def get_default_config():
    return {
        "AGENT": {
            "enabled": True,
            "mode": "fallback_only",
            "dom_first": True,
            "allow_native_input": True,
            "auto_execute_confidence": 0.74,
            "max_recovery_attempts": 2,
            "takeover_timeout_ms": 3000,
            "save_takeover_screenshots": True,
            "safe_pause_on_challenge": True,
        },
        "BOT_CONFIG": {
            "headless_mode": False,
            "time_sync_source": "irctc_server",
            "tatkal_time": "BOOK_NOW",
            "click_delay_ms": 0,
            "retry_attempts": 3,
            "screenshot_on_success": True,
            "screenshot_during_execute": False,
            "page_load_timeout": 25000,
            "login_wait_timeout": 300000,
            "otp_wait_timeout": 300000,
            "payment_wait_timeout": 600000,
            "block_unnecessary_resources": True,
            "audio_alert_on_captcha": True,
            "continuous_time_sync": True,
            "time_sync_interval_sec": 30,
        },
        "BROWSER": {
            "use_direct_profile": True,
            "profile_path": "",
            "profile_dir": "",
            "close_chrome_before_launch": True,
            "chrome_executable": "",
        },
        "IRCTC_CREDENTIALS": {
            "username": "",
            "password": "",
        },
        "JOURNEY_DETAILS": {
            "from_station": "",
            "from_station_name": "",
            "to_station": "",
            "to_station_name": "",
            "journey_date": "",
            "quota": "TATKAL",
            "class": "3A",
            "class_full": "AC 3 Tier",
            "train_number": "",
            "train_name": "",
        },
        "PASSENGERS": [],
        "PASSENGER_GROUPS": {
            "all_passengers": [],
        },
        "ACTIVE_GROUP": "all_passengers",
        "CONTACT_DETAILS": {
            "mobile": "",
            "country_code": "91",
        },
        "PAYMENT": {
            "mode": "UPI",
            "upi_id": "",
            "card_number": "",
            "card_expiry": "",
            "card_cvv": "",
            "card_holder_name": "",
            "bank_name": "",
            "preferred_gateway": "IRCTC iPay",
        },
        "AADHAAR": {
            "authenticated": True,
            "linked_mobile": "",
        },
    }


def load_config():
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                config = json.load(f)
            default = get_default_config()
            for key in default:
                if key not in config:
                    config[key] = default[key]
                elif isinstance(default[key], dict):
                    for sub_key in default[key]:
                        if sub_key not in config[key]:
                            config[key][sub_key] = default[key][sub_key]
            creds = config.setdefault("IRCTC_CREDENTIALS", {})
            creds["username"] = os.environ.get("IRCTC_USERNAME", creds.get("username", ""))
            creds["password"] = os.environ.get("IRCTC_PASSWORD", creds.get("password", ""))
            journey = config.get("JOURNEY_DETAILS", {})
            if journey:
                journey["class_full"] = get_class_full_name(journey.get("class", "3A"))
            return config
        except (json.JSONDecodeError, IOError):
            return get_default_config()
    return get_default_config()


def save_config(config):
    safe_config = json.loads(json.dumps(config))
    creds = safe_config.setdefault("IRCTC_CREDENTIALS", {})
    if os.environ.get("IRCTC_USERNAME"):
        creds["username"] = ""
    if os.environ.get("IRCTC_PASSWORD"):
        creds["password"] = ""
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(safe_config, f, indent=2, ensure_ascii=False)
