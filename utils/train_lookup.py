import json
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
TRAINS_FILE = os.path.join(DATA_DIR, "trains.json")

_train_data = None


def _load_train_data():
    global _train_data
    if _train_data is not None:
        return _train_data
    if os.path.exists(TRAINS_FILE):
        try:
            with open(TRAINS_FILE, "r", encoding="utf-8") as f:
                _train_data = json.load(f)
        except (json.JSONDecodeError, IOError):
            _train_data = {}
    else:
        _train_data = {}
    return _train_data


def get_train_name(train_number):
    data = _load_train_data()
    return data.get(str(train_number).strip())


def search_trains(query):
    data = _load_train_data()
    query = query.strip().upper()
    results = []
    for number, name in data.items():
        if query in number or query in name.upper():
            results.append((number, name))
    return results[:20]


def get_train_count():
    return len(_load_train_data())


def reload():
    global _train_data
    _train_data = None
    _load_train_data()
