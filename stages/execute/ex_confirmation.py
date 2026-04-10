"""
EX-8: Confirmation & PNR Extraction.

Extracts PNR, saves booking log, sends notification.
Target: 1 second.
"""
import json
import os
from datetime import datetime

from agent import GoalType
from speedcore.js_injector import EXTRACT_PNR
from utils.helpers import take_screenshot
from utils.notifier import notify_critical

LOGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "logs")


class ExecuteConfirmation:
    def __init__(self, page, config, event_bus, agent=None):
        self.page = page
        self.config = config
        self.event_bus = event_bus
        self.agent = agent

    async def execute(self):
        self.event_bus.emit("log",
                            message="[EX-8] Extracting confirmation...",
                            level="phase")

        # Extract PNR
        pnr = await self.page.evaluate(EXTRACT_PNR)
        if not pnr:
            recovered = await self._attempt_recovery("pnr not found on confirmation page")
            if recovered:
                pnr = await self.page.evaluate(EXTRACT_PNR)

        if pnr:
            self.event_bus.emit("log",
                                message=f"PNR: {pnr}",
                                level="phase")
            notify_critical("BOOKING CONFIRMED!", f"PNR: {pnr}")
        else:
            self.event_bus.emit("log",
                                message="PNR not found - check manually",
                                level="info")
            notify_critical("Booking Status", "Check browser for booking status")

        # Take confirmation screenshot (always, even if screenshots disabled)
        screenshot_name = f"confirmation-PNR-{pnr}" if pnr else "confirmation-check-manually"
        await take_screenshot(self.page, screenshot_name, force=True)

        # Build booking details
        journey = self.config["JOURNEY_DETAILS"]
        active_group = self.config.get("ACTIVE_GROUP", "all_passengers")
        groups = self.config.get("PASSENGER_GROUPS", {})
        passenger_names = groups.get(active_group, [])

        booking_details = {
            "pnr": pnr or "CHECK_MANUALLY",
            "timestamp": datetime.now().isoformat(),
            "train_number": journey.get("train_number", ""),
            "train_name": journey.get("train_name", ""),
            "from": journey.get("from_station", ""),
            "to": journey.get("to_station", ""),
            "date": journey.get("journey_date", ""),
            "class": journey.get("class", ""),
            "quota": journey.get("quota", ""),
            "passengers": passenger_names,
            "status": "CONFIRMED" if pnr else "CHECK_MANUALLY",
        }

        # Save to booking log
        self._save_booking_log(booking_details)

        self.event_bus.emit("log",
                            message=f"[EX-8] Booking saved: {booking_details['status']}",
                            level="phase")

        return booking_details

    def _save_booking_log(self, details):
        """Append booking to logs/bookings.json."""
        os.makedirs(LOGS_DIR, exist_ok=True)
        log_file = os.path.join(LOGS_DIR, "bookings.json")

        existing = []
        if os.path.exists(log_file):
            try:
                with open(log_file, "r", encoding="utf-8") as f:
                    existing = json.load(f)
            except (json.JSONDecodeError, IOError):
                existing = []

        existing.append(details)

        with open(log_file, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2, ensure_ascii=False)

        self.event_bus.emit("log",
                            message=f"Booking log saved to {log_file}",
                            level="info")

    async def _has_confirmation_signal(self):
        try:
            body = await self.page.evaluate("() => document.body.innerText.toUpperCase()")
        except Exception:
            return False
        return any(token in body for token in ["PNR", "BOOKING CONFIRMED", "TICKET DETAILS"])

    async def _attempt_recovery(self, reason):
        if not self.agent:
            return False
        return await self.agent.attempt_recovery(
            self.page,
            GoalType.RECOVER_CONFIRMATION,
            "EX8",
            validators=[self._has_confirmation_signal],
            failure_reason=reason,
        )
