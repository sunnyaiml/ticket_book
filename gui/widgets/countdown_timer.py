"""
Tatkal countdown timer widget.
"""
import customtkinter as ctk


class CountdownTimer(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(parent, fg_color="transparent")

        self.label = ctk.CTkLabel(
            self,
            text="Tatkal Countdown",
            font=ctk.CTkFont(size=12),
            text_color="#94a3b8",
        )
        self.label.pack()

        self.time_label = ctk.CTkLabel(
            self,
            text="--:--",
            font=ctk.CTkFont(size=28, weight="bold"),
            text_color="#f59e0b",
        )
        self.time_label.pack()

    def set_no_countdown(self, message="No Tatkal Countdown"):
        """Display when in GENERAL/BOOK_NOW mode."""
        self.label.configure(text=message)
        self.time_label.configure(text="READY", text_color="#22c55e")

    def set_prewarm_estimate(self, message):
        """Show estimated time until tatkal on the timer."""
        self.label.configure(text="Tatkal Countdown")
        self.time_label.configure(text=message, text_color="#60a5fa")

    def update_time(self, remaining_ms):
        if remaining_ms <= 0:
            self.time_label.configure(text="NOW!", text_color="#22c55e")
            return

        total_seconds = int(remaining_ms / 1000)
        minutes = total_seconds // 60
        seconds = total_seconds % 60
        self.time_label.configure(text=f"{minutes:02d}:{seconds:02d}")

        if total_seconds < 10:
            self.time_label.configure(text_color="#ef4444")
        elif total_seconds < 60:
            self.time_label.configure(text_color="#f59e0b")
        else:
            self.time_label.configure(text_color="#3b82f6")

    def reset(self):
        self.label.configure(text="Tatkal Countdown")
        self.time_label.configure(text="--:--", text_color="#f59e0b")
