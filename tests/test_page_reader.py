import asyncio

from core.page_reader import PageReader


class _Acc:
    def __init__(self, snapshot):
        self._snapshot = snapshot

    async def snapshot(self):
        return self._snapshot


class _Page:
    def __init__(self, snapshot):
        self.accessibility = _Acc(snapshot)


def test_find_button_by_semantics_returns_selector():
    snap = {
        "role": "document",
        "children": [
            {"role": "button", "name": "Book Now", "disabled": False},
        ],
    }
    reader = PageReader(_Page(snap))
    selector = asyncio.run(reader.find_button("book now"))
    assert selector == '[role="button"][aria-label*="Book Now"]'


def test_get_page_type_detects_payment():
    snap = {
        "role": "document",
        "children": [
            {"role": "heading", "name": "Payment Options"},
            {"role": "button", "name": "Pay"},
        ],
    }
    reader = PageReader(_Page(snap))
    assert asyncio.run(reader.get_page_type()) == "PAYMENT"
