import json
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
STATIONS_FILE = os.path.join(DATA_DIR, "stations.json")

_station_data = None


def _load_station_data():
    global _station_data
    if _station_data is not None:
        return _station_data
    if os.path.exists(STATIONS_FILE):
        try:
            with open(STATIONS_FILE, "r", encoding="utf-8") as f:
                _station_data = json.load(f)
        except (json.JSONDecodeError, IOError):
            _station_data = {}
    else:
        _station_data = {}
    return _station_data


def get_station_name(station_code):
    if station_code is None:
        return None
    data = _load_station_data()
    return data.get(str(station_code).strip().upper())


def search_stations(query):
    data = _load_station_data()
    query = (query or "").strip().upper()
    if not query:
        return []
    results = []
    for code, name in data.items():
        if code.startswith(query) or query in name.upper():
            results.append((code, name))
    return results[:20]


def get_station_count():
    return len(_load_station_data())


def reload():
    global _station_data
    _station_data = None
    _load_station_data()
