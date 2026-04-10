"""
Dashboard tab - live log, timers, and human action panel.
"""
import customtkinter as ctk
from datetime import datetime

from gui.widgets.countdown_timer import CountdownTimer
from gui.widgets.elapsed_timer import ElapsedTimer


class DashboardTab(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(parent, fg_color="#0f172a")

        # Timer row
        timer_frame = ctk.CTkFrame(self, fg_color="#1e293b", corner_radius=8)
        timer_frame.pack(fill="x", padx=10, pady=(10, 5))

        self.countdown = CountdownTimer(timer_frame)
        self.countdown.pack(side="left", padx=20, pady=10)

        sep = ctk.CTkFrame(timer_frame, width=1, fg_color="#334155")
        sep.pack(side="left", fill="y", padx=10, pady=5)

        self.elapsed = ElapsedTimer(timer_frame)
        self.elapsed.pack(side="left", padx=20, pady=10)

        sep2 = ctk.CTkFrame(timer_frame, width=1, fg_color="#334155")
        sep2.pack(side="left", fill="y", padx=10, pady=5)

        agent_frame = ctk.CTkFrame(timer_frame, fg_color="transparent")
        agent_frame.pack(side="left", padx=10, pady=10)

        agent_title = ctk.CTkLabel(agent_frame, text="Recovery Agent",
                                   font=ctk.CTkFont(size=12, weight="bold"),
                                   text_color="#94a3b8")
        agent_title.pack(anchor="w")

        self.agent_status = ctk.CTkLabel(agent_frame, text="idle",
                                         font=ctk.CTkFont(size=18, weight="bold"),
                                         text_color="#f8fafc")
        self.agent_status.pack(anchor="w")

        self.agent_detail = ctk.CTkLabel(agent_frame, text="No takeover",
                                         font=ctk.CTkFont(size=11),
                                         text_color="#64748b")
        self.agent_detail.pack(anchor="w")

        # Live log
        log_header = ctk.CTkLabel(self, text="Live Log",
                                   font=ctk.CTkFont(size=12, weight="bold"),
                                   text_color="#94a3b8")
        log_header.pack(anchor="w", padx=12, pady=(10, 2))

        self.log_text = ctk.CTkTextbox(
            self,
            font=ctk.CTkFont(size=11, family="Consolas"),
            fg_color="#0c1222",
            text_color="#e2e8f0",
            corner_radius=6,
            state="disabled",
        )
        self.log_text.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # Configure log colors
        self.log_text.tag_config("phase", foreground="#60a5fa")
        self.log_text.tag_config("info", foreground="#94a3b8")
        self.log_text.tag_config("success", foreground="#4ade80")
        self.log_text.tag_config("error", foreground="#f87171")
        self.log_text.tag_config("timestamp", foreground="#475569")

    def append_log(self, message, level="info"):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"[{timestamp}] ", "timestamp")
        self.log_text.insert("end", f"{message}\n", level)
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def set_no_countdown(self):
        self.countdown.set_no_countdown()

    def set_prewarm_estimate(self, estimate_text):
        self.countdown.set_prewarm_estimate(estimate_text)

    def reset_timers(self):
        self.countdown.reset()
        self.elapsed.reset()
        self.set_agent_status("idle", "No takeover")

    def set_agent_status(self, status, detail=""):
        colors = {
            "idle": "#f8fafc",
            "takeover": "#f59e0b",
            "challenge_pause": "#f97316",
            "retrying": "#38bdf8",
            "failed": "#f87171",
            "low_confidence": "#c084fc",
        }
        self.agent_status.configure(text=status, text_color=colors.get(status, "#f8fafc"))
        self.agent_detail.configure(text=detail or "No takeover")
