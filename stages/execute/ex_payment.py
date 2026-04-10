"""
EX-7: Payment Gateway Selection + Human Payment.

Selects payment gateway, clicks Pay & Book, waits for human to complete payment.
Target: 2-3 seconds automated + human payment time.
"""
import asyncio

from agent import GoalType
from config.selectors import SELECTORS
from speedcore.selector_resolver import resolver
from utils.helpers import race_with_human_done
from utils.notifier import notify_critical

S_PAYMENT = SELECTORS["PAYMENT"]


class ExecutePayment:
    def __init__(self, page, config, event_bus, human_done_event, show_human_wait, hide_human_wait, agent=None):
        self.page = page
        self.config = config
        self.event_bus = event_bus
        self.human_done_event = human_done_event
        self.show_human_wait = show_human_wait
        self.hide_human_wait = hide_human_wait
        self.agent = agent

    async def execute(self):
        self.event_bus.emit("log", message="[EX-7] Payment selection...", level="phase")

        # Wait for payment page to load
        await self._wait_for_payment_page()

        # Select payment gateway
        await self._select_payment_gateway()

        # Click Pay & Book
        await self._click_pay_button()

        # Notify human to complete payment
        payment_mode = self.config["PAYMENT"].get("mode", "UPI")
        notify_critical("Complete Payment",
                        f"Complete the {payment_mode} payment NOW!")

        if self.show_human_wait:
            self.show_human_wait(
                f"Complete the {payment_mode} payment on your phone/browser.\n"
                "Click DONE when payment is complete."
            )

        # Wait for confirmation or human done
        timeout = self.config["BOT_CONFIG"].get("payment_wait_timeout", 600000)

        async def wait_for_confirmation():
            while True:
                try:
                    body = await self.page.evaluate(
                        "() => document.body.innerText"
                    )
                    body_upper = body.upper()
                    if any(signal in body_upper for signal in [
                        "PNR", "BOOKING CONFIRMED", "YOUR BOOKING",
                        "TICKET DETAILS", "BOOKING STATUS"
                    ]):
                        return
                except Exception:
                    pass
                await asyncio.sleep(1)

        await race_with_human_done(
            asyncio.wait_for(wait_for_confirmation(), timeout=timeout / 1000),
            self.human_done_event,
            description="Payment completion"
        )

        if self.hide_human_wait:
            self.hide_human_wait()

        self.event_bus.emit("log", message="[EX-7] Payment completed", level="phase")

    async def _wait_for_payment_page(self):
        """Wait for payment options to be visible."""
        try:
            loc, _ = await resolver.wait_and_resolve(
                self.page,
                [S_PAYMENT["PAY_TYPE_CONTAINER"], S_PAYMENT["BANK_TYPE"]],
                timeout=15000,
            )
            if loc:
                self.event_bus.emit("log",
                                    message="Payment page loaded",
                                    level="info")
                return
            recovered = await self._attempt_recovery("payment page controls were not visible")
            if not recovered:
                self.event_bus.emit("log",
                                    message="Payment page controls not visible",
                                    level="error")
        except Exception:
            recovered = await self._attempt_recovery("payment page load timeout")
            if not recovered:
                self.event_bus.emit("log",
                                    message="Payment page load timeout",
                                    level="error")

    async def _select_payment_gateway(self):
        """Select the preferred payment gateway."""
        payment_mode = self.config["PAYMENT"].get("mode", "UPI")
        preferred_gateway = self.config["PAYMENT"].get("preferred_gateway", "IRCTC iPay")

        self.event_bus.emit("log",
                            message=f"Selecting gateway: {payment_mode} / {preferred_gateway}",
                            level="info")

        # Find bank type options
        try:
            bank_types = self.page.locator(S_PAYMENT["BANK_TYPE"])
            count = await bank_types.count()

            for i in range(count):
                text = await bank_types.nth(i).text_content()
                text_upper = (text or "").upper().strip()

                # Match based on payment mode
                if payment_mode == "UPI" and ("UPI" in text_upper or "IPAY" in text_upper or "BHIM" in text_upper):
                    await bank_types.nth(i).click()
                    self.event_bus.emit("log",
                                        message=f"Selected UPI gateway: {text_upper}",
                                        level="info")
                    return
                elif payment_mode == "CARD" and ("CARD" in text_upper or "DEBIT" in text_upper or "CREDIT" in text_upper):
                    await bank_types.nth(i).click()
                    self.event_bus.emit("log",
                                        message=f"Selected Card gateway: {text_upper}",
                                        level="info")
                    return
                elif payment_mode == "NET_BANKING" and "NET" in text_upper:
                    await bank_types.nth(i).click()
                    self.event_bus.emit("log",
                                        message=f"Selected Net Banking gateway: {text_upper}",
                                        level="info")
                    await self._select_bank()
                    return

            # Fallback: click first option
            if count > 0:
                await bank_types.first.click()
                self.event_bus.emit("log",
                                    message="Selected first payment option as fallback",
                                    level="info")
                return True
        except Exception as e:
            self.event_bus.emit("log",
                                message=f"Gateway selection error: {e}",
                                level="error")
        return await self._attempt_recovery("payment gateway selection failed")

    async def _select_bank(self):
        """Select specific bank for net banking."""
        bank_name = self.config["PAYMENT"].get("bank_name", "")
        if not bank_name:
            return

        await asyncio.sleep(0.5)
        try:
            banks = self.page.locator(S_PAYMENT["BANK_SELECTION"] + " .bank-type")
            count = await banks.count()
            for i in range(count):
                text = await banks.nth(i).text_content()
                if bank_name.upper() in (text or "").upper():
                    await banks.nth(i).click()
                    return
        except Exception:
            pass

    async def _click_pay_button(self):
        """Click Pay & Book button."""
        await asyncio.sleep(0.5)
        try:
            loc, sel = await resolver.resolve(
                self.page, [S_PAYMENT["PAY_BUTTON"]], timeout=5000
            )
            if loc:
                await loc.click()
                self.event_bus.emit("log",
                                    message="Pay & Book clicked",
                                    level="info")
                return True
        except Exception as e:
            self.event_bus.emit("log",
                                message=f"Pay button click failed: {e}",
                                level="error")
        return await self._attempt_recovery("pay button click failed")

    async def _is_payment_page_visible(self):
        for selector in [S_PAYMENT["PAY_TYPE_CONTAINER"], S_PAYMENT["BANK_TYPE"]]:
            try:
                if await self.page.locator(selector).first.is_visible():
                    return True
            except Exception:
                continue
        return False

    async def _attempt_recovery(self, reason):
        if not self.agent:
            return False
        return await self.agent.attempt_recovery(
            self.page,
            GoalType.RECOVER_PAYMENT_SELECTION,
            "EX7",
            validators=[self._is_payment_page_visible],
            failure_reason=reason,
        )
