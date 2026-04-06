"""
Header frame with title, status badge, and live clock.
"""
import customtkinter as ctk
from datetime import datetime


class HeaderFrame(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(parent, fg_color="#0f172a", height=50)
        self.pack_propagate(False)

        # Title
        self.title_label = ctk.CTkLabel(
            self,
            text="IRCTC Tatkal v3.0",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color="#f8fafc",
        )
        self.title_label.pack(side="left", padx=15)

        # Clock
        self.clock_label = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=14, family="Consolas"),
            text_color="#94a3b8",
        )
        self.clock_label.pack(side="right", padx=15)

        # Status badge
        self.status_badge = ctk.CTkLabel(
            self,
            text="  IDLE  ",
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color="#334155",
            corner_radius=8,
            text_color="#94a3b8",
        )
        self.status_badge.pack(side="right", padx=10)

        self._update_clock()

    def _update_clock(self):
        now = datetime.now().strftime("%H:%M:%S")
        self.clock_label.configure(text=now)
        self.after(1000, self._update_clock)

    def set_status(self, state):
        colors = {
            "IDLE": ("#334155", "#94a3b8"),
            "PREWARMING": ("#92400e", "#fbbf24"),
            "STANDBY": ("#1e40af", "#60a5fa"),
            "EXECUTING": ("#166534", "#4ade80"),
            "COMPLETED": ("#166534", "#22c55e"),
            "ERROR": ("#991b1b", "#f87171"),
        }
        fg, text_color = colors.get(state, ("#334155", "#94a3b8"))
        self.status_badge.configure(text=f"  {state}  ", fg_color=fg, text_color=text_color)
