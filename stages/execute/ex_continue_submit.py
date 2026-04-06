"""
EX-5: Click Continue and handle page transition.

Clicks Continue button and waits for review/payment page.
Target: 0.5 seconds (click) + page transition time.
"""
import asyncio

from config.selectors import SELECTORS
from speedcore.selector_resolver import resolver


class ExecuteContinueSubmit:
    def __init__(self, page, config, event_bus):
        self.page = page
        self.config = config
        self.event_bus = event_bus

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
            self.event_bus.emit("log",
                                message="Continue button not found!",
                                level="error")
            return

        # Wait for page transition
        await asyncio.sleep(2)

        self.event_bus.emit("log", message="[EX-5] Continue submitted", level="phase")
