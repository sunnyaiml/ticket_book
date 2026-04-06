import asyncio
import time
from datetime import datetime

from utils.logger import log_action, log_error, log_warn
from config.constants import NTP_SERVER, TIME_SYNC_SAMPLES


class TimeSync:
    def __init__(self, config):
        self.offset = 0  # ms difference: serverTime - localTime
        self.sync_method = config["BOT_CONFIG"].get("time_sync_source", "irctc_server")
        self.synced = False

    async def sync_with_irctc(self, page):
        try:
            server_time = await page.evaluate("""async () => {
                const response = await fetch('/nget/train-search', { method: 'HEAD' });
                return response.headers.get('Date');
            }""")

            if server_time:
                from email.utils import parsedate_to_datetime
                server_date = parsedate_to_datetime(server_time)
                server_ms = server_date.timestamp() * 1000
                local_ms = time.time() * 1000
                self.offset = server_ms - local_ms
                self.synced = True
                log_action("Time synced with IRCTC server", {
                    "offset": f"{self.offset:.0f}ms",
                    "serverTime": server_time,
                })
        except Exception as err:
            log_error("IRCTC time sync failed", err)

    async def sync_with_ntp(self):
        try:
            import ntplib
            client = ntplib.NTPClient()
            response = client.request(NTP_SERVER, version=3)
            ntp_time_ms = response.tx_time * 1000
            local_ms = time.time() * 1000
            self.offset = ntp_time_ms - local_ms
            self.synced = True
            log_action("Time synced with NTP", {"offset": f"{self.offset:.0f}ms"})
        except Exception as err:
            log_error("NTP sync failed", err)

    async def calibrate(self, page):
        """Calibrate time with multiple samples for accuracy."""
        offsets = []

        for i in range(TIME_SYNC_SAMPLES):
            await self.sync_with_irctc(page)
            if self.synced:
                offsets.append(self.offset)
            await asyncio.sleep(0.3)

        if len(offsets) == 0:
            log_warn("IRCTC sync failed, falling back to NTP")
            await self.sync_with_ntp()
            if self.synced:
                offsets.append(self.offset)

        if len(offsets) > 0:
            offsets.sort()
            self.offset = offsets[len(offsets) // 2]
            self.synced = True
            log_action("Time calibration complete", {
                "samples": len(offsets),
                "medianOffset": f"{self.offset:.0f}ms",
            })
        else:
            log_warn("Time sync failed completely - using system time")
            self.offset = 0

    async def recalibrate_single(self, page):
        """Quick single-sample recalibration during standby."""
        await self.sync_with_irctc(page)

    def get_current_time(self):
        return datetime.fromtimestamp((time.time() * 1000 + self.offset) / 1000)

    def get_ms_until_tatkal_time(self, tatkal_time_str):
        now = self.get_current_time()
        hours, minutes, seconds = map(int, tatkal_time_str.split(":"))
        target = now.replace(hour=hours, minute=minutes, second=seconds, microsecond=0)
        return (target.timestamp() - now.timestamp()) * 1000
