"""
Fast multi-candidate selector resolution with caching.

Primary optimization: tries live-verified selector first with short timeout,
only falls back if it fails. Caches resolved selectors for the session.
"""
import asyncio
import time


class SelectorResolver:
    def __init__(self):
        self._cache = {}

    async def resolve(self, page, selectors, timeout=3000):
        """
        Try each selector candidate and return (locator, matched_selector)
        for the first visible match.

        Uses cached selector if available. Returns (None, None) if no match.
        """
        if isinstance(selectors, str):
            selectors = [selectors]

        if not selectors:
            return None, None

        # Check cache first
        cache_key = tuple(selectors)
        if cache_key in self._cache:
            cached_sel = self._cache[cache_key]
            try:
                loc = page.locator(cached_sel).first
                if await loc.is_visible():
                    return loc, cached_sel
            except Exception:
                del self._cache[cache_key]

        # Try each selector
        deadline = time.time() * 1000 + max(0, timeout)
        while time.time() * 1000 < deadline:
            for sel in selectors:
                try:
                    loc = page.locator(sel).first
                    if await loc.is_visible():
                        self._cache[cache_key] = sel
                        return loc, sel
                except Exception:
                    continue
            await asyncio.sleep(0.05)

        return None, None

    async def resolve_all(self, page, selectors, timeout=3000):
        """Resolve and return ALL matching elements for the first successful selector."""
        if isinstance(selectors, str):
            selectors = [selectors]

        deadline = time.time() * 1000 + max(0, timeout)
        while time.time() * 1000 < deadline:
            for sel in selectors:
                try:
                    count = await page.locator(sel).count()
                    if count > 0:
                        return page.locator(sel), sel, count
                except Exception:
                    continue
            await asyncio.sleep(0.05)
        return None, None, 0

    async def click_first(self, page, selectors, timeout=3000):
        """Resolve and click the first matching visible element."""
        loc, sel = await self.resolve(page, selectors, timeout)
        if loc:
            await loc.click()
            return sel
        return None

    async def wait_and_resolve(self, page, selectors, timeout=10000):
        """Wait longer for a selector to appear (for page transitions)."""
        return await self.resolve(page, selectors, timeout)

    def clear_cache(self):
        self._cache.clear()


# Global instance
resolver = SelectorResolver()
