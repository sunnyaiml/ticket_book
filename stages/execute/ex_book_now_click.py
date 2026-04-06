"""
EX-1: Precision Book Now Click.

5ms spin-wait for tatkal time, then click Book Now with retry.
Handles intermediate confirmation modals.
Target: 0-2 seconds.
"""
import asyncio
import time

from config.selectors import SELECTORS
from config.constants import SPIN_WAIT_RESOLUTION_MS
from speedcore.selector_resolver import resolver
from speedcore.network_interceptor import NetworkInterceptor

S_TRAINS = SELECTORS["TRAINS"]


class ExecuteBookNowClick:
    def __init__(self, page, config, event_bus, time_sync, book_now_selectors):
        self.page = page
        self.config = config
        self.event_bus = event_bus
        self.time_sync = time_sync
        self.train_row_index = None
        self.train_number = None

        if isinstance(book_now_selectors, dict):
            self.book_now_selectors = (
                book_now_selectors.get("selectors") or S_TRAINS["BOOK_NOW_CANDIDATES"]
            )
            self.train_row_index = book_now_selectors.get("train_row_index")
            self.train_number = book_now_selectors.get("train_number")
        else:
            self.book_now_selectors = book_now_selectors or S_TRAINS["BOOK_NOW_CANDIDATES"]

    async def execute(self):
        tatkal_time = self.config["BOT_CONFIG"].get("tatkal_time", "BOOK_NOW")
        click_delay_ms = self.config["BOT_CONFIG"].get("click_delay_ms", 0)

        if tatkal_time != "BOOK_NOW":
            self.event_bus.emit("log",
                                message=f"[EX-1] Waiting for tatkal time: {tatkal_time}",
                                level="phase")
            await self._precision_wait(tatkal_time, click_delay_ms)

        self.event_bus.emit("log", message="[EX-1] Clicking Book Now...", level="phase")

        interceptor = NetworkInterceptor(self.page, self.event_bus)
        booking_page_task = asyncio.create_task(
            interceptor.wait_for_booking_page(timeout=2500)
        )

        # Click with retry
        max_retries = self.config["BOT_CONFIG"].get("retry_attempts", 3)
        clicked = False
        for attempt in range(max_retries):
            try:
                if await self._click_row_scoped_book_now():
                    self.event_bus.emit(
                        "log",
                        message=f"Book Now clicked (attempt {attempt + 1}, row-scoped)",
                        level="info",
                    )
                    clicked = True
                    break

                loc, sel = await resolver.resolve(
                    self.page, self.book_now_selectors, timeout=2000
                )
                if loc:
                    await loc.click()
                    self.event_bus.emit("log",
                                        message=f"Book Now clicked (attempt {attempt + 1}) via {sel}",
                                        level="info")
                    clicked = True
                    break
            except Exception as e:
                self.event_bus.emit("log",
                                    message=f"Click attempt {attempt + 1} failed: {e}",
                                    level="info")
            await asyncio.sleep(0.15)

        if not clicked:
            booking_page_task.cancel()
            raise RuntimeError("Failed to click Book Now button after all retries")

        # Handle intermediate screens (confirmation modals, class selection)
        await self._handle_intermediate_screens(booking_page_task)

        self.event_bus.emit("log", message="[EX-1] Book Now clicked successfully", level="phase")

    async def _precision_wait(self, tatkal_time_str, click_delay_ms):
        """High-precision wait for tatkal time."""
        ms_remaining = self.time_sync.get_ms_until_tatkal_time(tatkal_time_str)

        if ms_remaining <= 0:
            return

        # Coarse sleep until 2 seconds before
        if ms_remaining > 2000:
            coarse_sleep = (ms_remaining - 2000) / 1000
            self.event_bus.emit("log",
                                message=f"Coarse wait: {coarse_sleep:.1f}s",
                                level="info")
            await asyncio.sleep(coarse_sleep)

        # Fine-grained spin-wait for remaining time
        spin_resolution = SPIN_WAIT_RESOLUTION_MS / 1000
        while True:
            ms_remaining = self.time_sync.get_ms_until_tatkal_time(tatkal_time_str)
            if ms_remaining <= click_delay_ms:
                break
            await asyncio.sleep(spin_resolution)

    async def _handle_intermediate_screens(self, booking_page_task):
        """Handle fast confirmation flow without blocking for seconds."""
        await asyncio.sleep(0.05)

        # Station/date mismatch confirmation appears quickly when it exists.
        await self._click_confirmation_yes(max_wait_ms=1200)

        # Any "Continue" or "Proceed" buttons
        continue_selectors = [
            'button:has-text("Continue")',
            'button:has-text("Proceed")',
            'button:has-text("Yes")',
        ]
        for sel in continue_selectors:
            try:
                btn = self.page.locator(sel).first
                if await btn.is_visible():
                    await btn.click()
                    self.event_bus.emit("log",
                                        message=f"Clicked intermediate: {sel}",
                                        level="info")
                    await asyncio.sleep(0.1)
            except Exception:
                continue

        try:
            await asyncio.wait_for(booking_page_task, timeout=0.5)
        except asyncio.TimeoutError:
            booking_page_task.cancel()
        except Exception:
            pass

    async def _click_row_scoped_book_now(self):
        """Try clicking enabled Book Now inside the selected train row first."""
        if self.train_row_index is None:
            return False

        row = self.page.locator(".form-group.no-pad.bull-back.border-all").nth(self.train_row_index)
        candidates = [
            "button.btnDefault.train_Search:not(.disable-book)",
            'button:has-text("Book Now"):not(.disable-book)',
        ]

        for sel in candidates:
            try:
                btn = row.locator(sel).first
                if await btn.is_visible() and await btn.is_enabled():
                    await btn.click()
                    return True
            except Exception:
                continue
        return False

    async def _click_confirmation_yes(self, max_wait_ms=1200):
        """Poll briefly for confirmation modal and click Yes when it appears."""
        selectors = [
            S_TRAINS["CONFIRM_YES"],
            '.ui-dialog button:has-text("Yes")',
            'button:has-text("Yes")',
        ]

        deadline = time.time() + (max_wait_ms / 1000)
        while time.time() < deadline:
            for sel in selectors:
                try:
                    btn = self.page.locator(sel).first
                    if await btn.is_visible():
                        await btn.click()
                        self.event_bus.emit("log",
                                            message=f"Clicked confirmation Yes button via {sel}",
                                            level="info")
                        await asyncio.sleep(0.05)
                        return True
                except Exception:
                    continue
            await asyncio.sleep(0.05)
        return False
