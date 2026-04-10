import asyncio

from stages.execute.ex_continue_submit import ExecuteContinueSubmit


class _VisibleLocator:
    def __init__(self, visible=True):
        self.visible = visible

    @property
    def first(self):
        return self

    async def is_visible(self):
        return self.visible


class _DummyPage:
    def __init__(self, vis_map):
        self.vis_map = vis_map

    def locator(self, selector):
        return _VisibleLocator(self.vis_map.get(selector, False))


def test_wait_for_review_or_payment_page_exits_early():
    ex = ExecuteContinueSubmit(page=None, config={}, event_bus=None, agent=None)
    state = {"count": 0}

    async def fake_check():
        state["count"] += 1
        return state["count"] >= 2

    ex._is_review_or_payment_page = fake_check  # type: ignore[attr-defined]
    result = asyncio.run(ex._wait_for_review_or_payment_page(timeout_ms=400, poll_ms=50))
    assert result is True
    assert state["count"] == 2


def test_is_review_or_payment_page_true_when_payment_visible():
    page = _DummyPage({"#pay-type": True})
    ex = ExecuteContinueSubmit(page=page, config={}, event_bus=None, agent=None)
    assert asyncio.run(ex._is_review_or_payment_page()) is True
