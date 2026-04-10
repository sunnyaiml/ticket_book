import asyncio

from agent.controller import RecoveryAgent
from agent.types import GoalType, PageLabel, PerceptionSnapshot
from core.event_bus import EventBus


class DummyLocator:
    def __init__(self, visible=True, on_click=None, box=None):
        self.visible = visible
        self.on_click = on_click
        self.box = box or {"x": 10, "y": 10, "width": 20, "height": 20}

    @property
    def first(self):
        return self

    async def is_visible(self):
        return self.visible

    async def click(self):
        if self.on_click:
            self.on_click()

    async def bounding_box(self):
        return self.box


class DummyKeyboard:
    async def press(self, _key):
        return None


class DummyPage:
    def __init__(self, locator_map):
        self.locator_map = locator_map
        self.keyboard = DummyKeyboard()
        self.url = "https://www.irctc.co.in"

    def locator(self, selector):
        return self.locator_map.get(selector, DummyLocator(visible=False))

    def get_by_text(self, text, exact=False):
        return self.locator_map.get(f"text:{text}", DummyLocator(visible=False))

    async def evaluate(self, _script):
        return True

    async def title(self):
        return "IRCTC"


def test_recovery_agent_clicks_and_resumes(monkeypatch):
    bus = EventBus()
    emitted = []
    bus.subscribe("agent_resume", lambda **data: emitted.append(data))
    config = {"AGENT": {"enabled": True, "mode": "fallback_only", "auto_execute_confidence": 0.74, "max_recovery_attempts": 1, "takeover_timeout_ms": 1000, "save_takeover_screenshots": False}}
    agent = RecoveryAgent(config, bus)

    state = {"ready": False}
    page = DummyPage({"button.search_btn.train_Search": DummyLocator(on_click=lambda: state.update(ready=True))})

    snapshot = PerceptionSnapshot(
        phase="PW3",
        goal=GoalType.RECOVER_TRAIN_RESULTS,
        url=page.url,
        title="IRCTC",
        page_label=PageLabel.TRAIN_RESULTS,
        body_text="BOOK NOW",
        visible_selectors={},
        screenshot_path=None,
        window_bounds=None,
        challenge_detected=False,
        metrics={},
    )

    monkeypatch.setattr("agent.controller.capture_snapshot", lambda *_args, **_kwargs: asyncio.sleep(0, result=snapshot))

    async def validator():
        return state["ready"]

    result = asyncio.run(agent.attempt_recovery(page, GoalType.RECOVER_TRAIN_RESULTS, "PW3", [validator], "test"))

    assert result is True
    assert emitted


def test_native_guardrail_rejects_point_outside_window(monkeypatch):
    bus = EventBus()
    config = {"AGENT": {"enabled": True, "mode": "fallback_only", "allow_native_input": True}}
    agent = RecoveryAgent(config, bus)
    page = DummyPage({})
    locator = DummyLocator(visible=True, box={"x": 10, "y": 10, "width": 20, "height": 20})
    snapshot = PerceptionSnapshot(
        phase="EX7",
        goal=GoalType.RECOVER_PAYMENT_SELECTION,
        url=page.url,
        title="IRCTC",
        page_label=PageLabel.PAYMENT,
        body_text="",
        visible_selectors={},
        screenshot_path=None,
        window_bounds=None,
        challenge_detected=False,
        metrics={"screenX": 0, "screenY": 0, "outerWidth": 100, "innerWidth": 80, "outerHeight": 100, "innerHeight": 70, "devicePixelRatio": 1.0},
    )

    class Bounds:
        left = 0
        top = 0
        right = 50
        bottom = 50
        title = "Google Chrome"
        hwnd = 1

    monkeypatch.setattr("agent.controller.ensure_foreground", lambda *_args, **_kwargs: Bounds())
    monkeypatch.setattr("agent.controller.get_foreground_window_bounds", lambda: Bounds())
    monkeypatch.setattr("agent.controller.compute_screen_point", lambda *_args, **_kwargs: (500, 500))

    result = asyncio.run(agent._native_click_locator(page, locator, snapshot))
    assert result is False
