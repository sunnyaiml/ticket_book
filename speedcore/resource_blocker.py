"""
Block unnecessary network resources for faster page loads during execution.

Blocks analytics, tracking, fonts, and non-essential images.
NEVER blocks CAPTCHA images.
"""


async def setup_resource_blocking(page, enabled=True):
    """Set up resource blocking routes on the page."""
    if not enabled:
        return

    async def handle_route(route):
        url = route.request.url.lower()

        # Never block CAPTCHA images
        if "captcha" in url:
            await route.continue_()
            return

        # Block analytics and tracking
        blocked_patterns = [
            "google-analytics", "googletagmanager", "analytics",
            "facebook.net", "doubleclick.net", "adservice",
            "hotjar", "clarity.ms", "mouseflow",
        ]
        for pattern in blocked_patterns:
            if pattern in url:
                await route.abort()
                return

        await route.continue_()

    async def block_fonts(route):
        await route.abort()

    # Block analytics scripts
    await page.route("**/*analytics*", handle_route)
    await page.route("**/*googletagmanager*", handle_route)
    await page.route("**/*doubleclick*", handle_route)

    # Block web fonts (saves bandwidth)
    await page.route("**/*.woff", block_fonts)
    await page.route("**/*.woff2", block_fonts)


async def remove_resource_blocking(page):
    """Remove all route handlers (e.g., before CAPTCHA page)."""
    await page.unroute("**/*analytics*")
    await page.unroute("**/*googletagmanager*")
    await page.unroute("**/*doubleclick*")
    await page.unroute("**/*.woff")
    await page.unroute("**/*.woff2")
