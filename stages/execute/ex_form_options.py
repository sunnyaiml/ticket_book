"""
EX-4: Set Form Options.

Sets loyalty skip, auto-upgrade, confirm berths, insurance,
mobile number, and payment type in a single JS evaluation.
Target: 1-2 seconds.
"""
from speedcore.js_injector import SET_FORM_OPTIONS, SELECT_PAYMENT_TYPE


class ExecuteFormOptions:
    def __init__(self, page, config, event_bus):
        self.page = page
        self.config = config
        self.event_bus = event_bus

    async def execute(self):
        self.event_bus.emit("log", message="[EX-4] Setting form options...", level="phase")

        mobile = self.config["CONTACT_DETAILS"].get("mobile", "")
        payment_mode = self.config["PAYMENT"].get("mode", "UPI")

        # Set all options via single JS evaluation
        results = await self.page.evaluate(SET_FORM_OPTIONS, {"mobile": mobile})
        self.event_bus.emit("log",
                            message=f"Form options set: {results}",
                            level="info")

        # Select payment type
        payment_result = await self.page.evaluate(SELECT_PAYMENT_TYPE, payment_mode)
        if payment_result:
            self.event_bus.emit("log",
                                message=f"Payment type set: {payment_mode}",
                                level="info")
        else:
            self.event_bus.emit("log",
                                message=f"Could not set payment type: {payment_mode}",
                                level="info")

        self.event_bus.emit("log", message="[EX-4] Form options complete", level="phase")
