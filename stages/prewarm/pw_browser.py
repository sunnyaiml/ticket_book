"""
PW-1: Browser Initialization.

Launches Playwright with persistent Chrome context.
Target: 3-5 seconds (down from 15-30s in v2).
"""
from speedcore.resource_blocker import setup_resource_blocking


class PrewarmBrowser:
    def __init__(self, browser_manager, event_bus):
        self.browser_manager = browser_manager
        self.event_bus = event_bus

    async def execute(self):
        self.event_bus.emit("log", message="[PW-1] Launching browser...", level="phase")

        page = await self.browser_manager.launch()
        await self.browser_manager.navigate_to_irctc()

        # Set up resource blocking for faster loads
        block_enabled = self.browser_manager.config["BOT_CONFIG"].get(
            "block_unnecessary_resources", True
        )
        await setup_resource_blocking(page, block_enabled)

        # Dismiss any popups/modals
        try:
            from speedcore.js_injector import DISMISS_POPUPS
            await page.evaluate(DISMISS_POPUPS)
        except Exception:
            pass

        # Wait for search form to be present
        try:
            await page.wait_for_selector(
                "app-train-search, p-autocomplete, .search_btn",
                timeout=15000,
            )
        except Exception:
            self.event_bus.emit("log",
                                message="Search form not detected, page may still be loading",
                                level="info")

        self.event_bus.emit("log", message="[PW-1] Browser ready", level="phase")
        return page
