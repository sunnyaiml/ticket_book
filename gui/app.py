"""
Main GUI Application.

Tab-based layout with header, phase progress, and three tabs:
Config, Dashboard, History.
"""
import asyncio
import threading
import customtkinter as ctk

from config.config_manager import load_config, save_config
from core.event_bus import EventBus
from core.orchestrator import BookingOrchestrator
from utils.logger import set_gui_callback

from gui.frames.header_frame import HeaderFrame
from gui.frames.phase_progress_frame import PhaseProgressFrame
from gui.frames.config_tab import ConfigTab
from gui.frames.dashboard_tab import DashboardTab
from gui.frames.history_tab import HistoryTab
from gui.widgets.human_done_overlay import HumanDoneOverlay


class IRCTCApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("IRCTC Tatkal Booking v3.0")
        self.geometry("1100x820")
        self.minsize(900, 700)
        self.configure(fg_color="#0f172a")

        # Load config
        self.config_data = load_config()

        # Event bus
        self.event_bus = EventBus()
        self._setup_event_listeners()

        # Orchestrator (created on start)
        self.orchestrator = None
        self.bot_thread = None

        # Build UI
        self._build_ui()

        # Human done overlay
        self.human_overlay = HumanDoneOverlay(self, self._on_human_done)

        # Set logger callback
        set_gui_callback(self._log_callback)

    def _build_ui(self):
        # Header
        self.header = HeaderFrame(self)
        self.header.pack(fill="x")

        # Phase progress
        self.phase_progress = PhaseProgressFrame(self)
        self.phase_progress.pack(fill="x")

        # Separator
        sep = ctk.CTkFrame(self, height=1, fg_color="#334155")
        sep.pack(fill="x")

        # Tab buttons
        tab_frame = ctk.CTkFrame(self, fg_color="#0f172a", height=40)
        tab_frame.pack(fill="x")
        tab_frame.pack_propagate(False)

        self.tab_buttons = {}
        self.tab_frames = {}

        for name in ["Config", "Dashboard", "History"]:
            btn = ctk.CTkButton(
                tab_frame, text=name, font=ctk.CTkFont(size=13),
                fg_color="transparent", hover_color="#1e293b",
                text_color="#94a3b8", height=36, corner_radius=0,
                command=lambda n=name: self._switch_tab(n),
            )
            btn.pack(side="left", padx=2, pady=2)
            self.tab_buttons[name] = btn

        # Tab content area
        self.tab_container = ctk.CTkFrame(self, fg_color="#0f172a")
        self.tab_container.pack(fill="both", expand=True)

        # Create tabs
        self.config_tab = ConfigTab(self.tab_container, self.config_data, self._save_config)
        self.dashboard_tab = DashboardTab(self.tab_container)
        self.history_tab = HistoryTab(self.tab_container)

        self.tab_frames = {
            "Config": self.config_tab,
            "Dashboard": self.dashboard_tab,
            "History": self.history_tab,
        }

        # Show Config tab by default
        self._switch_tab("Config")

        # Bottom buttons
        btn_frame = ctk.CTkFrame(self, fg_color="#0f172a", height=55)
        btn_frame.pack(fill="x", side="bottom")
        btn_frame.pack_propagate(False)

        self.start_btn = ctk.CTkButton(
            btn_frame, text="START PREWARM",
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#c2410c", hover_color="#ea580c",
            text_color="white", height=40, width=180,
            corner_radius=8, command=self._on_start,
        )
        self.start_btn.pack(side="left", padx=15, pady=8)

        self.execute_btn = ctk.CTkButton(
            btn_frame, text="EXECUTE NOW",
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#166534", hover_color="#22c55e",
            text_color="white", height=40, width=150,
            corner_radius=8, command=self._on_execute,
            state="disabled",
        )
        self.execute_btn.pack(side="left", padx=5, pady=8)

        self.stop_btn = ctk.CTkButton(
            btn_frame, text="STOP",
            font=ctk.CTkFont(size=14, weight="bold"),
            fg_color="#991b1b", hover_color="#b91c1c",
            text_color="white", height=40, width=100,
            corner_radius=8, command=self._on_stop,
            state="disabled",
        )
        self.stop_btn.pack(side="right", padx=15, pady=8)

    def _switch_tab(self, name):
        for tab_name, frame in self.tab_frames.items():
            frame.pack_forget()
        self.tab_frames[name].pack(fill="both", expand=True)

        for btn_name, btn in self.tab_buttons.items():
            if btn_name == name:
                btn.configure(fg_color="#1e40af", text_color="#f8fafc")
            else:
                btn.configure(fg_color="transparent", text_color="#94a3b8")

    def _setup_event_listeners(self):
        self.event_bus.subscribe("log", self._on_log)
        self.event_bus.subscribe("phase_change", self._on_phase_change)
        self.event_bus.subscribe("state_change", self._on_state_change)
        self.event_bus.subscribe("timer_tick", self._on_timer_tick)
        self.event_bus.subscribe("timing", self._on_timing)
        self.event_bus.subscribe("error", self._on_error)
        self.event_bus.subscribe("prewarm_timing", self._on_prewarm_timing)
        self.event_bus.subscribe("agent_status", self._on_agent_status)
        self.event_bus.subscribe("agent_takeover", self._on_agent_takeover)
        self.event_bus.subscribe("agent_resume", self._on_agent_resume)

    def _on_log(self, message="", level="info"):
        self.after(0, lambda: self.dashboard_tab.append_log(message, level))

    def _on_phase_change(self, stage="", phase="", status=""):
        self.after(0, lambda: self.phase_progress.update_phase(stage, phase, status))

    def _on_state_change(self, old_state="", new_state=""):
        self.after(0, lambda: self._update_state_ui(new_state))

    def _on_timer_tick(self, remaining_ms=0):
        self.after(0, lambda: self.dashboard_tab.countdown.update_time(remaining_ms))

    def _on_timing(self, phase="", elapsed_ms=0):
        self.after(0, lambda: self.dashboard_tab.elapsed.update_phase_detail(phase, elapsed_ms))

    def _on_error(self, message="", exception=""):
        self.after(0, lambda: self.dashboard_tab.append_log(
            f"ERROR: {message} ({exception})", "error"))

    def _on_prewarm_timing(self, tatkal_time="", ms_remaining=0, mode=""):
        if mode == "GENERAL":
            self.after(0, lambda: self.dashboard_tab.set_no_countdown())
        else:
            minutes = int(ms_remaining / 60000)
            self.after(0, lambda: self.dashboard_tab.set_prewarm_estimate(
                f"~{minutes}m to {tatkal_time}"))

    def _on_agent_status(self, status="", phase="", goal=""):
        detail = f"{phase} - {goal}" if phase or goal else "No takeover"
        self.after(0, lambda: self.dashboard_tab.set_agent_status(status or "idle", detail))

    def _on_agent_takeover(self, phase="", goal="", attempt=0, reason=""):
        detail = f"{phase} / {goal} / attempt {attempt}"
        if reason:
            detail = f"{detail} / {reason}"
        self.after(0, lambda: self.dashboard_tab.set_agent_status("takeover", detail))

    def _on_agent_resume(self, phase="", goal="", status=""):
        detail = f"{phase} / {goal} / {status or 'resumed'}"
        self.after(0, lambda: self.dashboard_tab.set_agent_status("idle", detail))

    def _update_state_ui(self, state):
        self.header.set_status(state)

        if state == "IDLE":
            self.start_btn.configure(text="START PREWARM", state="normal")
            self.execute_btn.configure(state="disabled")
            self.stop_btn.configure(state="disabled")
        elif state == "PREWARMING":
            self.start_btn.configure(text="PREWARMING...", state="disabled")
            self.stop_btn.configure(state="normal")
            self._switch_tab("Dashboard")
        elif state == "STANDBY":
            self.start_btn.configure(text="PREWARM DONE", state="disabled")
            self.execute_btn.configure(state="normal")
            self.stop_btn.configure(state="normal")
        elif state == "EXECUTING":
            self.execute_btn.configure(text="EXECUTING...", state="disabled")
            self.stop_btn.configure(state="normal")
        elif state == "COMPLETED":
            self.start_btn.configure(text="START PREWARM", state="normal")
            self.execute_btn.configure(text="EXECUTE NOW", state="disabled")
            self.stop_btn.configure(state="disabled")
            self.history_tab.refresh()
        elif state == "ERROR":
            self.start_btn.configure(text="START PREWARM", state="normal")
            self.execute_btn.configure(text="EXECUTE NOW", state="disabled")
            self.stop_btn.configure(state="disabled")

    def _save_config(self):
        self.config_tab.collect_config()
        save_config(self.config_data)

    def _on_start(self):
        """Start prewarm stage."""
        self.config_tab.collect_config()
        save_config(self.config_data)

        # Reset UI
        self.phase_progress.reset()
        self.dashboard_tab.clear_log()
        self.dashboard_tab.reset_timers()

        # Create orchestrator
        self.orchestrator = BookingOrchestrator(self.config_data, self.event_bus)
        self.orchestrator.set_human_wait_callbacks(
            self._show_human_wait, self._hide_human_wait
        )

        # Run prewarm in background thread
        self.bot_thread = threading.Thread(target=self._run_prewarm, daemon=True)
        self.bot_thread.start()

    def _on_execute(self):
        """Manually trigger execute stage."""
        if self.orchestrator:
            self.bot_thread = threading.Thread(target=self._run_execute, daemon=True)
            self.bot_thread.start()

    def _on_stop(self):
        """Stop the campaign."""
        if self.orchestrator:
            self.orchestrator.stop()

    def _run_prewarm(self):
        """Run prewarm in asyncio event loop."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self.orchestrator.prewarm())
            # After prewarm, auto-wait for tatkal time
            loop.run_until_complete(self.orchestrator.auto_execute_at_tatkal_time())
        except Exception as e:
            self.event_bus.emit("error", message=f"Prewarm error: {e}", exception=str(e))
            self.after(0, lambda: self._update_state_ui("ERROR"))
        finally:
            loop.close()

    def _run_execute(self):
        """Run execute in asyncio event loop."""
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self.orchestrator.execute())
        except Exception as e:
            self.event_bus.emit("error", message=f"Execute error: {e}", exception=str(e))
            self.after(0, lambda: self._update_state_ui("ERROR"))
        finally:
            loop.close()

    def _show_human_wait(self, message):
        self.after(0, lambda: self.human_overlay.show(message))

    def _hide_human_wait(self):
        self.after(0, lambda: self.human_overlay.hide())

    def _on_human_done(self):
        if self.orchestrator:
            self.orchestrator.signal_human_done()

    def _log_callback(self, message, level):
        self.after(0, lambda: self.dashboard_tab.append_log(message, level))
