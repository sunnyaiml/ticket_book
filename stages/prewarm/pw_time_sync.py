"""
PW-5: Time Synchronization.

Calibrates time offset with IRCTC server using 5 samples.
Target: 2-3 seconds.
"""


class PrewarmTimeSync:
    def __init__(self, page, config, event_bus, time_sync):
        self.page = page
        self.config = config
        self.event_bus = event_bus
        self.time_sync = time_sync

    async def execute(self):
        self.event_bus.emit("log", message="[PW-5] Calibrating time...", level="phase")

        await self.time_sync.calibrate(self.page)

        if self.time_sync.synced:
            self.event_bus.emit("log",
                                message=f"[PW-5] Time synced, offset: {self.time_sync.offset:.0f}ms",
                                level="phase")
        else:
            self.event_bus.emit("log",
                                message="[PW-5] Time sync failed, using system time",
                                level="info")
