"""
Network response interceptors for IRCTC API endpoints.

Pre-registers response waiters BEFORE triggering actions to eliminate
race conditions where the response arrives before the waiter is set up.
"""
import asyncio

from config.constants import API_LOGIN, API_TRAIN_SEARCH, API_TRAIN_LIST, API_AVAILABILITY


class NetworkInterceptor:
    def __init__(self, page, event_bus):
        self.page = page
        self.event_bus = event_bus

    def create_response_waiter(self, url_pattern, timeout=25000):
        """Create a future that resolves when a matching response is received."""
        async def wait():
            try:
                response = await self.page.wait_for_event(
                    "response",
                    predicate=lambda r: url_pattern in r.url and r.status == 200,
                    timeout=timeout,
                )
                self.event_bus.emit("log",
                                    message=f"API response received: {url_pattern}",
                                    level="info")
                return response
            except Exception as e:
                self.event_bus.emit("log",
                                    message=f"API wait timeout for {url_pattern}: {e}",
                                    level="info")
                return None
        return wait()

    def wait_for_login(self, timeout=300000):
        return self.create_response_waiter(API_LOGIN, timeout)

    def wait_for_train_search(self, timeout=25000):
        """Wait for train search results API."""
        async def wait():
            try:
                response = await self.page.wait_for_event(
                    "response",
                    predicate=lambda r: (
                        (API_TRAIN_SEARCH in r.url or API_TRAIN_LIST in r.url)
                        and r.status == 200
                    ),
                    timeout=timeout,
                )
                self.event_bus.emit("log",
                                    message="Train search results received",
                                    level="info")
                return response
            except Exception:
                return None
        return wait()

    def wait_for_availability(self, timeout=15000):
        return self.create_response_waiter(API_AVAILABILITY, timeout)

    def wait_for_booking_page(self, timeout=25000):
        """Wait for any booking/passenger page API response."""
        async def wait():
            try:
                response = await self.page.wait_for_event(
                    "response",
                    predicate=lambda r: (
                        ("booking" in r.url.lower() or "passenger" in r.url.lower())
                        and r.status == 200
                    ),
                    timeout=timeout,
                )
                return response
            except Exception:
                return None
        return wait()

    def wait_for_payment_page(self, timeout=30000):
        """Wait for payment page to load."""
        async def wait():
            try:
                response = await self.page.wait_for_event(
                    "response",
                    predicate=lambda r: "payment" in r.url.lower() and r.status == 200,
                    timeout=timeout,
                )
                return response
            except Exception:
                return None
        return wait()
