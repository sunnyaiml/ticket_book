"""
Two-stage booking orchestrator.

Stage 1 (PREWARM): Run 5-10 min before tatkal - launches browser, logs in,
fills form, searches trains, selects train, syncs time, enters standby.

Stage 2 (EXECUTE): At tatkal time - clicks Book Now, fills passengers,
handles review/CAPTCHA, payment, extracts PNR.
"""
import asyncio
import time

from core.state_machine import CampaignState, CampaignStoppedError, StateMachine
from core.event_bus import EventBus
from core.browser_manager import BrowserManager
from agent import RecoveryAgent

from stages.prewarm.pw_browser import PrewarmBrowser
from stages.prewarm.pw_login import PrewarmLogin
from stages.prewarm.pw_journey_form import PrewarmJourneyForm
from stages.prewarm.pw_train_select import PrewarmTrainSelect
from stages.prewarm.pw_time_sync import PrewarmTimeSync
from stages.prewarm.pw_standby import PrewarmStandby

from stages.execute.ex_book_now_click import ExecuteBookNowClick
from stages.execute.ex_passengers import ExecutePassengers
from stages.execute.ex_form_options import ExecuteFormOptions
from stages.execute.ex_continue_submit import ExecuteContinueSubmit
from stages.execute.ex_review_captcha import ExecuteReviewCaptcha
from stages.execute.ex_payment import ExecutePayment
from stages.execute.ex_confirmation import ExecuteConfirmation

from utils.time_sync import TimeSync


class BookingOrchestrator:
    def __init__(self, config, event_bus: EventBus):
        self.config = config
        self.event_bus = event_bus
        self.state_machine = StateMachine(event_bus)
        self.browser_manager = BrowserManager(config, event_bus)
        self.agent = RecoveryAgent(config, event_bus)
        self.time_sync = TimeSync(config)
        self.page = None
        self.human_done_event = asyncio.Event()
        self.book_now_selectors = None

        # Callbacks for GUI
        self._show_human_wait = None
        self._hide_human_wait = None

    def set_human_wait_callbacks(self, show_fn, hide_fn):
        self._show_human_wait = show_fn
        self._hide_human_wait = hide_fn

    def signal_human_done(self):
        self.human_done_event.set()

    async def prewarm(self):
        """Stage 1: Prepare everything before tatkal time."""
        self.state_machine.reset()
        self.state_machine.transition(CampaignState.PREWARMING)

        # Emit prewarm timing info for dashboard
        tatkal_time = self.config["BOT_CONFIG"].get("tatkal_time", "BOOK_NOW")
        if tatkal_time != "BOOK_NOW":
            ms_remaining = self.time_sync.get_ms_until_tatkal_time(tatkal_time)
            self.event_bus.emit("prewarm_timing", tatkal_time=tatkal_time,
                                ms_remaining=ms_remaining, mode="TATKAL")
        else:
            self.event_bus.emit("prewarm_timing", tatkal_time="BOOK_NOW",
                                ms_remaining=0, mode="GENERAL")

        try:
            # PW-1: Launch browser
            self._emit_phase("prewarm", "PW1", "in_progress")
            pw_browser = PrewarmBrowser(self.browser_manager, self.event_bus)
            self.page = await pw_browser.execute()
            self._emit_phase("prewarm", "PW1", "done")
            self.state_machine.check_stopped()

            # PW-2: Login
            self._emit_phase("prewarm", "PW2", "in_progress")
            pw_login = PrewarmLogin(self.page, self.config, self.event_bus,
                                    self.human_done_event,
                                    self._show_human_wait, self._hide_human_wait,
                                    self.agent)
            await pw_login.execute()
            self._emit_phase("prewarm", "PW2", "done")
            self.state_machine.check_stopped()

            # PW-3: Journey form
            self._emit_phase("prewarm", "PW3", "in_progress")
            pw_form = PrewarmJourneyForm(self.page, self.config, self.event_bus, self.agent)
            await pw_form.execute()
            self._emit_phase("prewarm", "PW3", "done")
            self.state_machine.check_stopped()

            # PW-4: Train selection
            self._emit_phase("prewarm", "PW4", "in_progress")
            pw_train = PrewarmTrainSelect(self.page, self.config, self.event_bus, self.agent)
            self.book_now_selectors = await pw_train.execute()
            self._emit_phase("prewarm", "PW4", "done")
            self.state_machine.check_stopped()

            # PW-5: Time sync
            self._emit_phase("prewarm", "PW5", "in_progress")
            pw_sync = PrewarmTimeSync(self.page, self.config, self.event_bus, self.time_sync)
            await pw_sync.execute()
            self._emit_phase("prewarm", "PW5", "done")
            self.state_machine.check_stopped()

            # PW-6: Standby
            self._emit_phase("prewarm", "PW6", "in_progress")
            self.state_machine.transition(CampaignState.STANDBY)
            pw_standby = PrewarmStandby(self.config, self.event_bus, self.time_sync)
            pw_standby.enter_standby()
            self._emit_phase("prewarm", "PW6", "done")

            self.event_bus.emit("log", message="PREWARM COMPLETE - Ready for tatkal", level="phase")

        except CampaignStoppedError:
            self.event_bus.emit("log", message="Campaign stopped during prewarm", level="info")
            self._emit_phase("prewarm", "STOPPED", "error")
        except Exception as e:
            try:
                self.state_machine.transition(CampaignState.ERROR)
            except ValueError:
                old = self.state_machine.state
                self.state_machine.state = CampaignState.ERROR
                self.event_bus.emit("state_change",
                                    old_state=old.value,
                                    new_state=CampaignState.ERROR.value)
            self.event_bus.emit("error", message=f"Prewarm failed: {e}", exception=str(e))
            self._emit_phase("prewarm", "ERROR", "error")
            raise

    async def execute(self):
        """Stage 2: Speed-critical booking execution."""
        if self.state_machine.state != CampaignState.STANDBY:
            raise RuntimeError("Cannot execute: not in STANDBY state")

        self.state_machine.transition(CampaignState.EXECUTING)
        phase_timings = {}
        execute_start = time.perf_counter()

        try:
            # EX-1: Precision Book Now click
            t0 = time.perf_counter()
            self._emit_phase("execute", "EX1", "in_progress")
            ex_click = ExecuteBookNowClick(self.page, self.config, self.event_bus,
                                           self.time_sync, self.book_now_selectors)
            await ex_click.execute()
            phase_timings["EX1_book_now"] = (time.perf_counter() - t0) * 1000
            self._emit_phase("execute", "EX1", "done")
            self.state_machine.check_stopped()

            # EX-2 + EX-3: Wait for passenger form + fill passengers
            t0 = time.perf_counter()
            self._emit_phase("execute", "EX2", "in_progress")
            ex_passengers = ExecutePassengers(self.page, self.config, self.event_bus, self.agent)
            await ex_passengers.wait_for_passenger_form()
            phase_timings["EX2_form_load"] = (time.perf_counter() - t0) * 1000
            self._emit_phase("execute", "EX2", "done")
            self.state_machine.check_stopped()

            t0 = time.perf_counter()
            self._emit_phase("execute", "EX3", "in_progress")
            await ex_passengers.fill_passengers()
            phase_timings["EX3_passengers"] = (time.perf_counter() - t0) * 1000
            self._emit_phase("execute", "EX3", "done")
            self.state_machine.check_stopped()

            # EX-4: Form options (loyalty, insurance, berth, mobile, payment type)
            t0 = time.perf_counter()
            self._emit_phase("execute", "EX4", "in_progress")
            ex_options = ExecuteFormOptions(self.page, self.config, self.event_bus)
            await ex_options.execute()
            phase_timings["EX4_options"] = (time.perf_counter() - t0) * 1000
            self._emit_phase("execute", "EX4", "done")
            self.state_machine.check_stopped()

            # EX-5: Click Continue
            t0 = time.perf_counter()
            self._emit_phase("execute", "EX5", "in_progress")
            ex_continue = ExecuteContinueSubmit(self.page, self.config, self.event_bus, self.agent)
            await ex_continue.execute()
            phase_timings["EX5_continue"] = (time.perf_counter() - t0) * 1000
            self._emit_phase("execute", "EX5", "done")
            self.state_machine.check_stopped()

            # EX-6: Review CAPTCHA + OTP (human interaction)
            self._emit_phase("execute", "EX6", "in_progress")
            ex_review = ExecuteReviewCaptcha(self.page, self.config, self.event_bus,
                                             self.human_done_event,
                                             self._show_human_wait, self._hide_human_wait,
                                             self.agent)
            await ex_review.execute()
            self._emit_phase("execute", "EX6", "done")
            self.state_machine.check_stopped()

            # EX-7: Payment
            t0 = time.perf_counter()
            self._emit_phase("execute", "EX7", "in_progress")
            ex_payment = ExecutePayment(self.page, self.config, self.event_bus,
                                        self.human_done_event,
                                        self._show_human_wait, self._hide_human_wait,
                                        self.agent)
            await ex_payment.execute()
            phase_timings["EX7_payment"] = (time.perf_counter() - t0) * 1000
            self._emit_phase("execute", "EX7", "done")
            self.state_machine.check_stopped()

            # EX-8: Confirmation
            t0 = time.perf_counter()
            self._emit_phase("execute", "EX8", "in_progress")
            ex_confirm = ExecuteConfirmation(self.page, self.config, self.event_bus, self.agent)
            booking_details = await ex_confirm.execute()
            phase_timings["EX8_confirm"] = (time.perf_counter() - t0) * 1000
            self._emit_phase("execute", "EX8", "done")

            total_ms = (time.perf_counter() - execute_start) * 1000
            phase_timings["total_execute"] = total_ms

            self.state_machine.transition(CampaignState.COMPLETED)
            self.event_bus.emit("log",
                                message=f"BOOKING COMPLETE in {total_ms:.0f}ms",
                                level="phase")
            self.event_bus.emit("timing", phase="summary", elapsed_ms=total_ms)

            # Log per-phase timings
            for phase, ms in phase_timings.items():
                self.event_bus.emit("timing", phase=phase, elapsed_ms=ms)

            return booking_details

        except CampaignStoppedError:
            self.event_bus.emit("log", message="Campaign stopped during execution", level="info")
        except Exception as e:
            try:
                self.state_machine.transition(CampaignState.ERROR)
            except ValueError:
                old = self.state_machine.state
                self.state_machine.state = CampaignState.ERROR
                self.event_bus.emit("state_change",
                                    old_state=old.value,
                                    new_state=CampaignState.ERROR.value)
            self.event_bus.emit("error", message=f"Execution failed: {e}", exception=str(e))
            raise

    async def auto_execute_at_tatkal_time(self):
        """Wait in standby and auto-trigger execute at tatkal time."""
        if self.state_machine.state != CampaignState.STANDBY:
            return

        tatkal_time = self.config["BOT_CONFIG"].get("tatkal_time", "BOOK_NOW")

        if tatkal_time == "BOOK_NOW":
            return await self.execute()

        self.event_bus.emit("log", message=f"Waiting for tatkal time: {tatkal_time}", level="info")

        while not self.state_machine.stopped:
            ms_remaining = self.time_sync.get_ms_until_tatkal_time(tatkal_time)
            self.event_bus.emit("timer_tick", remaining_ms=ms_remaining)

            if ms_remaining <= 5000:
                return await self.execute()

            # Re-sync time periodically during standby
            if self.config["BOT_CONFIG"].get("continuous_time_sync", True):
                interval = self.config["BOT_CONFIG"].get("time_sync_interval_sec", 30)
                await asyncio.sleep(min(1, interval))
            else:
                await asyncio.sleep(1)

    def stop(self):
        """Stop the campaign."""
        self.state_machine.stop()
        self.human_done_event.set()

    def _emit_phase(self, stage, phase, status):
        self.event_bus.emit("phase_change", stage=stage, phase=phase, status=status)
