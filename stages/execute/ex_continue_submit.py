"""
EX-5: Click Continue and handle page transition.

Clicks Continue button and waits for review/payment page.
Target: 0.5 seconds (click) + page transition time.
"""
import asyncio

from agent import GoalType
from config.selectors import SELECTORS
from speedcore.selector_resolver import resolver


class ExecuteContinueSubmit:
    def __init__(self, page, config, event_bus, agent=None):
        self.page = page
        self.config = config
        self.event_bus = event_bus
        self.agent = agent

    async def execute(self):
        self.event_bus.emit("log", message="[EX-5] Clicking Continue...", level="phase")

        continue_candidates = SELECTORS["BUTTONS"]["CONTINUE_CANDIDATES"]

        loc, sel = await resolver.resolve(self.page, continue_candidates, timeout=5000)
        if loc:
            await loc.click()
            self.event_bus.emit("log",
                                message=f"Continue clicked: {sel}",
                                level="info")
        else:
            recovered = await self._attempt_recovery("continue button not found")
            if not recovered:
                self.event_bus.emit("log",
                                    message="Continue button not found!",
                                    level="error")
                return

        # Wait for page transition (fast-exit micro polling)
        if not await self._wait_for_review_or_payment_page(timeout_ms=2200, poll_ms=50):
            await self._attempt_recovery("review or payment page did not appear")

        self.event_bus.emit("log", message="[EX-5] Continue submitted", level="phase")

    async def _is_review_or_payment_page(self):
        checks = [
            SELECTORS["CAPTCHA"]["INPUT"],
            SELECTORS["PAYMENT"]["PAY_TYPE_CONTAINER"],
            SELECTORS["PAYMENT"]["BANK_TYPE"],
        ]
        for selector in checks:
            try:
                if await self.page.locator(selector).first.is_visible():
                    return True
            except Exception:
                continue
        return False

    async def _wait_for_review_or_payment_page(self, timeout_ms=2200, poll_ms=50):
        deadline = asyncio.get_event_loop().time() + (timeout_ms / 1000.0)
        while asyncio.get_event_loop().time() < deadline:
            if await self._is_review_or_payment_page():
                return True
            await asyncio.sleep(poll_ms / 1000.0)
        return False

    async def _attempt_recovery(self, reason):
        if not self.agent:
            return False
        return await self.agent.attempt_recovery(
            self.page,
            GoalType.RECOVER_REVIEW_OR_PAYMENT_PAGE,
            "EX5",
            validators=[self._is_review_or_payment_page],
            failure_reason=reason,
        )
