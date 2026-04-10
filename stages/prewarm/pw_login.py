"""
PW-2: Login Verification.

Checks login status, fills credentials if needed, waits for human CAPTCHA.
"""
import asyncio

from agent import GoalType
from config.selectors import SELECTORS
from speedcore.selector_resolver import resolver
from speedcore.network_interceptor import NetworkInterceptor
from speedcore.js_injector import DISMISS_POPUPS
from utils.helpers import race_with_human_done
from utils.notifier import notify_critical

S = SELECTORS["LOGIN"]


class PrewarmLogin:
    def __init__(self, page, config, event_bus, human_done_event, show_human_wait, hide_human_wait, agent=None):
        self.page = page
        self.config = config
        self.event_bus = event_bus
        self.human_done_event = human_done_event
        self.show_human_wait = show_human_wait
        self.hide_human_wait = hide_human_wait
        self.agent = agent

    async def execute(self):
        self.event_bus.emit("log", message="[PW-2] Checking login status...", level="phase")

        # Dismiss popups first
        try:
            await self.page.evaluate(DISMISS_POPUPS)
        except Exception:
            pass
        await asyncio.sleep(1)

        # Check if already logged in
        if await self._is_logged_in():
            self.event_bus.emit("log", message="[PW-2] Already logged in", level="phase")
            return

        # Need to log in
        self.event_bus.emit("log", message="[PW-2] Not logged in, starting login...", level="info")
        clicked_login = await self._click_login_link()
        if not clicked_login and not await self._attempt_recovery("login link not found"):
            raise RuntimeError("PW-2 failed: login link not found")
        await asyncio.sleep(1)

        # Fill credentials
        await self._fill_credentials()

        # Pre-register login API waiter BEFORE human solves CAPTCHA
        interceptor = NetworkInterceptor(self.page, self.event_bus)
        login_waiter = interceptor.wait_for_login(
            timeout=self.config["BOT_CONFIG"].get("login_wait_timeout", 300000)
        )

        # Notify human to solve CAPTCHA
        notify_critical("CAPTCHA Required", "Solve the login CAPTCHA and click Sign In!")
        if self.show_human_wait:
            self.show_human_wait("Solve the login CAPTCHA in the browser, then click DONE")

        # Wait for login API response or human done signal
        await race_with_human_done(
            login_waiter,
            self.human_done_event,
            description="Login CAPTCHA"
        )

        if self.hide_human_wait:
            self.hide_human_wait()

        # Verify login succeeded
        await asyncio.sleep(2)
        if await self._is_logged_in():
            self.event_bus.emit("log", message="[PW-2] Login successful", level="phase")
        else:
            recovered = await self._attempt_recovery("login did not complete cleanly")
            if recovered and await self._is_logged_in():
                self.event_bus.emit("log", message="[PW-2] Login recovered", level="phase")
            else:
                self.event_bus.emit("log",
                                    message="[PW-2] Login status unclear, proceeding...",
                                    level="info")

    async def _is_logged_in(self):
        """Check if user is logged in by looking for logged-in signals."""
        for sel in S["LOGGED_IN_CANDIDATES"]:
            try:
                loc = self.page.locator(sel).first
                if await loc.is_visible():
                    return True
            except Exception:
                continue

        # Fallback: check body text
        try:
            body_text = await self.page.evaluate("() => document.body.innerText.toUpperCase()")
            for signal in S["LOGGED_IN_SIGNALS"]:
                if signal in body_text:
                    return True
        except Exception:
            pass
        return False

    async def _click_login_link(self):
        """Click the LOGIN link using selector candidates, then JS fallback."""
        sel = await resolver.click_first(self.page, S["LOGIN_LINK_CANDIDATES"], timeout=5000)
        if sel:
            self.event_bus.emit("log", message=f"Clicked login link: {sel}", level="info")
            return True

        # JS fallback
        try:
            result = await self.page.evaluate(S["LOGIN_LINK_JS"])
            if result:
                self.event_bus.emit("log", message="Clicked login link via JS", level="info")
                return True
        except Exception:
            pass

        self.event_bus.emit("log", message="Could not find LOGIN link", level="error")
        return False

    async def _fill_credentials(self):
        """Fill username and password fields."""
        username = self.config["IRCTC_CREDENTIALS"].get("username", "")
        password = self.config["IRCTC_CREDENTIALS"].get("password", "")

        if not username or not password:
            self.event_bus.emit("log",
                                message="No credentials configured, skipping auto-fill",
                                level="info")
            return

        # Fill username
        for sel in S["USERNAME_CANDIDATES"]:
            try:
                loc = self.page.locator(sel).first
                if await loc.is_visible():
                    await loc.fill(username)
                    self.event_bus.emit("log", message="Username filled", level="info")
                    break
            except Exception:
                continue

        await asyncio.sleep(0.2)

        # Fill password
        try:
            loc = self.page.locator(S["PASSWORD"]).first
            if await loc.is_visible():
                await loc.fill(password)
                self.event_bus.emit("log", message="Password filled", level="info")
        except Exception:
            self.event_bus.emit("log", message="Could not fill password", level="error")

    async def _attempt_recovery(self, reason):
        if not self.agent:
            return False
        return await self.agent.attempt_recovery(
            self.page,
            GoalType.RECOVER_LOGIN,
            "PW2",
            validators=[self._is_logged_in],
            failure_reason=reason,
        )
