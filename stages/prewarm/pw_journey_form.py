"""
PW-3: Journey Form Filling.

Fills station, date, class, quota and clicks Search.
Optimized with JS injection for speed.
Target: 3-5 seconds (down from 5-10s in v2).
"""
import asyncio

from agent import GoalType
from config.selectors import SELECTORS
from config.constants import get_class_full_name
from speedcore.js_injector import (
    FILL_AUTOCOMPLETE_INPUT, RANK_AUTOCOMPLETE_ITEMS,
    CLICK_AUTOCOMPLETE_ITEM, SET_DATE, SELECT_DROPDOWN_ITEM,
    DISMISS_POPUPS,
)
from speedcore.selector_resolver import resolver
from speedcore.network_interceptor import NetworkInterceptor

S_SEARCH = SELECTORS["SEARCH"]


class PrewarmJourneyForm:
    def __init__(self, page, config, event_bus, agent=None):
        self.page = page
        self.config = config
        self.event_bus = event_bus
        self.journey = config["JOURNEY_DETAILS"]
        self.agent = agent

    async def execute(self):
        self.event_bus.emit("log", message="[PW-3] Filling journey form...", level="phase")

        # Dismiss popups
        try:
            await self.page.evaluate(DISMISS_POPUPS)
        except Exception:
            pass

        # Fill From station
        await self._fill_station(
            "origin",
            self.journey["from_station"],
            self.journey.get("from_station_name", ""),
        )

        # Fill To station
        await self._fill_station(
            "destination",
            self.journey["to_station"],
            self.journey.get("to_station_name", ""),
        )

        # Set date via JS injection
        await self._set_date(self.journey["journey_date"])

        # Set class dropdown
        await self._select_dropdown(
            S_SEARCH["CLASS_DROPDOWN"],
            get_class_full_name(self.journey.get("class", "3A")),
        )

        # Set quota dropdown
        await self._select_dropdown(
            S_SEARCH["QUOTA_DROPDOWN"],
            self.journey.get("quota", "TATKAL"),
        )

        # Pre-register search API interceptor BEFORE clicking search
        interceptor = NetworkInterceptor(self.page, self.event_bus)
        search_waiter = interceptor.wait_for_train_search(timeout=25000)

        # Click Search button
        sel = await resolver.click_first(
            self.page, S_SEARCH["SEARCH_BUTTON_CANDIDATES"], timeout=5000
        )
        if sel:
            self.event_bus.emit("log", message=f"Clicked Search: {sel}", level="info")
        else:
            self.event_bus.emit("log", message="Search button not found!", level="error")
            recovered = await self._attempt_recovery("search button not found")
            if not recovered:
                raise RuntimeError("PW-3 failed: search button not found")

        # Wait for search results
        await search_waiter
        results_ready = await self._wait_for_search_results_dom()
        if not results_ready:
            recovered = await self._attempt_recovery("train results did not load")
            if not recovered:
                raise RuntimeError("PW-3 failed: search results did not load")

        self.event_bus.emit("log", message="[PW-3] Search results loaded", level="phase")

    async def _fill_station(self, form_control_name, station_code, station_name):
        """Fill a station autocomplete using JS injection + dropdown selection."""
        self.event_bus.emit("log",
                            message=f"Filling station: {form_control_name} = {station_code}",
                            level="info")

        # Step 1: Set input value via JS
        result = await self.page.evaluate(
            FILL_AUTOCOMPLETE_INPUT,
            [form_control_name, station_code]
        )
        if not result:
            self.event_bus.emit("log",
                                message=f"Could not find {form_control_name} autocomplete",
                                level="error")
            return

        # Step 2: Wait for autocomplete panel
        await asyncio.sleep(0.2)
        try:
            await self.page.wait_for_selector(
                S_SEARCH["AUTOCOMPLETE_ITEMS"], timeout=2000
            )
        except Exception:
            self.event_bus.emit("log",
                                message=f"Autocomplete panel did not appear for {form_control_name}",
                                level="info")
            return

        # Step 3: Rank and click best match
        best_index = await self.page.evaluate(
            RANK_AUTOCOMPLETE_ITEMS,
            [station_code, station_name]
        )
        if best_index >= 0:
            await self.page.evaluate(CLICK_AUTOCOMPLETE_ITEM, best_index)
            self.event_bus.emit("log",
                                message=f"Selected station at index {best_index}",
                                level="info")
        else:
            # Fallback: click first item
            try:
                items = self.page.locator(S_SEARCH["AUTOCOMPLETE_ITEMS"])
                if await items.count() > 0:
                    await items.first.click()
                    self.event_bus.emit("log",
                                        message=f"Selected first autocomplete item as fallback",
                                        level="info")
            except Exception:
                pass

        await asyncio.sleep(0.1)

    async def _set_date(self, date_str):
        """Set journey date via JS injection."""
        self.event_bus.emit("log", message=f"Setting date: {date_str}", level="info")

        result = await self.page.evaluate(SET_DATE, date_str)
        if result:
            self.event_bus.emit("log", message="Date set via JS", level="info")
        else:
            # Fallback: type into input directly
            loc, sel = await resolver.resolve(
                self.page, S_SEARCH["DATE_INPUT_CANDIDATES"], timeout=3000
            )
            if loc:
                await loc.click(click_count=3)
                await loc.fill(date_str)
                self.event_bus.emit("log", message="Date set via fill()", level="info")

    async def _select_dropdown(self, dropdown_selector, item_text):
        """Select a PrimeNG dropdown item via JS."""
        self.event_bus.emit("log",
                            message=f"Selecting dropdown: {item_text}",
                            level="info")

        result = await self.page.evaluate(
            SELECT_DROPDOWN_ITEM,
            [dropdown_selector, item_text]
        )
        if result:
            self.event_bus.emit("log", message=f"Selected: {item_text}", level="info")
        else:
            # Fallback: Playwright click approach
            try:
                dropdown = self.page.locator(dropdown_selector)
                trigger = dropdown.locator(S_SEARCH["DROPDOWN_TRIGGER"])
                await trigger.click()
                await asyncio.sleep(0.1)

                items = self.page.locator(S_SEARCH["DROPDOWN_ITEM"])
                count = await items.count()
                for i in range(count):
                    text = await items.nth(i).text_content()
                    if item_text.upper() in (text or "").upper():
                        await items.nth(i).click()
                        break
            except Exception:
                self.event_bus.emit("log",
                                    message=f"Dropdown selection failed for {item_text}",
                                    level="error")

    async def _wait_for_search_results_dom(self):
        """Wait just long enough for the first train row to render."""
        selectors = [
            "app-train-avl-enq",
            ".form-group.no-pad.bull-back.border-all",
            ".bull-back",
        ]
        for sel in selectors:
            try:
                await self.page.wait_for_selector(sel, timeout=1500)
                return True
            except Exception:
                continue
        return False

    async def _attempt_recovery(self, reason):
        if not self.agent:
            return False

        async def has_results():
            return await self._wait_for_search_results_dom()

        return await self.agent.attempt_recovery(
            self.page,
            GoalType.RECOVER_TRAIN_RESULTS,
            "PW3",
            validators=[has_results],
            failure_reason=reason,
        )
