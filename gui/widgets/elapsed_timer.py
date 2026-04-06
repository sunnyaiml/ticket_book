"""
Elapsed timer showing Stage 2 execution time with per-phase splits.
"""
import customtkinter as ctk


class ElapsedTimer(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(parent, fg_color="transparent")

        self.label = ctk.CTkLabel(
            self,
            text="Execute Elapsed",
            font=ctk.CTkFont(size=12),
            text_color="#94a3b8",
        )
        self.label.pack()

        self.time_label = ctk.CTkLabel(
            self,
            text="--",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#22c55e",
        )
        self.time_label.pack()

        self.detail_label = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=10),
            text_color="#64748b",
        )
        self.detail_label.pack()

    def update_elapsed(self, elapsed_ms):
        seconds = elapsed_ms / 1000
        self.time_label.configure(text=f"{seconds:.1f}s")

    def update_phase_detail(self, phase, elapsed_ms):
        current = self.detail_label.cget("text")
        entry = f"{phase}: {elapsed_ms:.0f}ms"
        if current:
            self.detail_label.configure(text=f"{current} | {entry}")
        else:
            self.detail_label.configure(text=entry)

    def reset(self):
        self.time_label.configure(text="--")
        self.detail_label.configure(text="")
