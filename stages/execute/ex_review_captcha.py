"""
EX-6: Review Page CAPTCHA + Aadhaar OTP.

Human interaction point - waits for CAPTCHA solve and optional OTP.
Audio alert when CAPTCHA appears.
"""
import asyncio

from agent import GoalType
from config.selectors import SELECTORS
from utils.helpers import race_with_human_done
from utils.notifier import notify_critical

S_CAPTCHA = SELECTORS["CAPTCHA"]
S_PAYMENT = SELECTORS["PAYMENT"]


class ExecuteReviewCaptcha:
    def __init__(self, page, config, event_bus, human_done_event, show_human_wait, hide_human_wait, agent=None):
        self.page = page
        self.config = config
        self.event_bus = event_bus
        self.human_done_event = human_done_event
        self.show_human_wait = show_human_wait
        self.hide_human_wait = hide_human_wait
        self.agent = agent

    async def execute(self):
        self.event_bus.emit("log",
                            message="[EX-6] Checking for review page CAPTCHA...",
                            level="phase")

        # Check if we're already on payment page (CAPTCHA skipped)
        if await self._is_payment_page():
            self.event_bus.emit("log",
                                message="[EX-6] CAPTCHA skipped, already on payment page",
                                level="phase")
            return

        # Wait for CAPTCHA or payment page
        has_captcha = await self._wait_for_captcha_or_payment()

        if not has_captcha:
            if not await self._is_payment_page():
                await self._attempt_recovery("review or payment page not visible after continue")
            self.event_bus.emit("log",
                                message="[EX-6] No CAPTCHA detected, proceeding",
                                level="phase")
            return

        # CAPTCHA found - alert human
        self.event_bus.emit("log",
                            message="[EX-6] CAPTCHA detected! Waiting for human...",
                            level="phase")

        notify_critical("CAPTCHA Required",
                        "Solve the review CAPTCHA and click Continue!")

        if self.show_human_wait:
            self.show_human_wait(
                "Solve the CAPTCHA on the review page.\n"
                "If OTP is required, enter it too.\n"
                "Then click DONE."
            )

        # Wait for human to solve CAPTCHA + OTP and proceed
        timeout = self.config["BOT_CONFIG"].get("otp_wait_timeout", 300000)

        async def wait_for_payment_page():
            while True:
                if await self._is_payment_page():
                    return
                await asyncio.sleep(0.5)

        await race_with_human_done(
            asyncio.wait_for(wait_for_payment_page(), timeout=timeout / 1000),
            self.human_done_event,
            description="Review CAPTCHA + OTP"
        )

        if self.hide_human_wait:
            self.hide_human_wait()

        self.event_bus.emit("log",
                            message="[EX-6] Review page completed",
                            level="phase")

    async def _is_payment_page(self):
        """Check if payment page is showing."""
        try:
            loc = self.page.locator(S_PAYMENT["PAY_TYPE_CONTAINER"]).first
            if await loc.is_visible():
                return True
        except Exception:
            pass
        try:
            loc = self.page.locator(S_PAYMENT["BANK_TYPE"]).first
            if await loc.is_visible():
                return True
        except Exception:
            pass
        return False

    async def _attempt_recovery(self, reason):
        if not self.agent:
            return False

        async def validator():
            return await self._is_payment_page() or await self.page.locator(S_CAPTCHA["INPUT"]).first.is_visible()

        return await self.agent.attempt_recovery(
            self.page,
            GoalType.RECOVER_REVIEW_OR_PAYMENT_PAGE,
            "EX6",
            validators=[validator],
            failure_reason=reason,
        )

    async def _wait_for_captcha_or_payment(self):
        """Wait for either CAPTCHA input or payment page to appear."""
        for _ in range(60):  # 30 seconds max
            # Check for CAPTCHA
            try:
                captcha = self.page.locator(S_CAPTCHA["INPUT"]).first
                if await captcha.is_visible():
                    return True
            except Exception:
                pass

            # Check for payment page
            if await self._is_payment_page():
                return False

            # Check for OTP text
            try:
                body = await self.page.evaluate(
                    "() => document.body.innerText.toUpperCase()"
                )
                if "OTP" in body or "AADHAAR" in body:
                    return True
            except Exception:
                pass

            await asyncio.sleep(0.5)

        return False
