"""
PW-6: Enter Standby Mode.

Everything is ready. Countdown to tatkal time.
"""


class PrewarmStandby:
    def __init__(self, config, event_bus, time_sync):
        self.config = config
        self.event_bus = event_bus
        self.time_sync = time_sync

    def enter_standby(self):
        tatkal_time = self.config["BOT_CONFIG"].get("tatkal_time", "BOOK_NOW")

        if tatkal_time == "BOOK_NOW":
            self.event_bus.emit("log",
                                message="[PW-6] STANDBY - Mode: BOOK_NOW (immediate)",
                                level="phase")
        else:
            ms_remaining = self.time_sync.get_ms_until_tatkal_time(tatkal_time)
            minutes = int(ms_remaining / 60000)
            seconds = int((ms_remaining % 60000) / 1000)
            self.event_bus.emit("log",
                                message=f"[PW-6] STANDBY - Tatkal at {tatkal_time} "
                                        f"({minutes}m {seconds}s remaining)",
                                level="phase")
            self.event_bus.emit("timer_tick", remaining_ms=ms_remaining)
