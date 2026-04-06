"""
Constants for IRCTC Tatkal Booking v3.
"""

# URLs
IRCTC_BASE_URL = "https://www.irctc.co.in"
IRCTC_TRAIN_SEARCH_URL = f"{IRCTC_BASE_URL}/nget/train-search"

# Tatkal times
TATKAL_AC_TIME = "10:00:00"       # AC classes: 1A, 2A, 3A, 3E, CC, EV
TATKAL_NON_AC_TIME = "11:00:00"   # Non-AC classes: SL, 2S, FC
GENERAL_BOOKING_TIME = "08:00:00"

# Class codes
CLASS_CODES = {
    "1A": "FIRST AC",
    "2A": "AC 2 Tier",
    "3A": "AC 3 Tier",
    "3E": "AC 3 Economy",
    "SL": "Sleeper",
    "CC": "AC Chair Car",
    "2S": "Second Sitting",
    "FC": "First Class",
    "EV": "Vistadome AC",
}


def get_class_full_name(travel_class: str) -> str:
    """Return normalized full class label from compact code."""
    code = (travel_class or "").strip().upper()
    return CLASS_CODES.get(code, code)

# Class categories for tatkal timing
AC_CLASSES = {"1A", "2A", "3A", "3E", "CC", "EV"}
NON_AC_CLASSES = {"SL", "2S", "FC"}


def determine_tatkal_time(quota: str, travel_class: str) -> str:
    """Return the appropriate tatkal_time based on quota and class."""
    if quota in ("TATKAL", "PREMIUM TATKAL"):
        if travel_class in NON_AC_CLASSES:
            return TATKAL_NON_AC_TIME
        return TATKAL_AC_TIME
    return "BOOK_NOW"

# Quota codes
QUOTA_CODES = {
    "GENERAL": "GENERAL",
    "TATKAL": "TATKAL",
    "PREMIUM TATKAL": "PREMIUM TATKAL",
    "LADIES": "LADIES",
    "PHYSICALLY HANDICAPPED": "PHYSICALLY HANDICAPPED",
    "DUTY PASS": "DUTY PASS",
}

# Timeouts (ms)
DEFAULT_SELECTOR_TIMEOUT = 3000
DEFAULT_PAGE_LOAD_TIMEOUT = 25000
DEFAULT_LOGIN_WAIT_TIMEOUT = 300000      # 5 min
DEFAULT_OTP_WAIT_TIMEOUT = 300000        # 5 min
DEFAULT_PAYMENT_WAIT_TIMEOUT = 600000    # 10 min
SPIN_WAIT_RESOLUTION_MS = 5              # 5ms precision for tatkal click

# Browser
DESKTOP_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)
DEFAULT_VIEWPORT = {"width": 1920, "height": 1080}

# API endpoints to intercept
API_LOGIN = "auth/v1/login"
API_TRAIN_SEARCH = "trainbtwnstns"
API_TRAIN_LIST = "/train-list"
API_AVAILABILITY = "/availability"

# NTP
NTP_SERVER = "time.google.com"
TIME_SYNC_SAMPLES = 5
