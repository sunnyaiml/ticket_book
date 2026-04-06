"""
History tab - past bookings from logs/bookings.json.
"""
import json
import os
import customtkinter as ctk

LOGS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "logs")


class HistoryTab(ctk.CTkScrollableFrame):
    def __init__(self, parent):
        super().__init__(parent, fg_color="#0f172a")
        self.refresh()

    def refresh(self):
        # Clear existing content
        for widget in self.winfo_children():
            widget.destroy()

        bookings = self._load_bookings()
        if not bookings:
            lbl = ctk.CTkLabel(self, text="No bookings yet",
                               font=ctk.CTkFont(size=14),
                               text_color="#64748b")
            lbl.pack(pady=50)
            return

        # Header
        header = ctk.CTkFrame(self, fg_color="#1e293b", corner_radius=6)
        header.pack(fill="x", padx=5, pady=5)
        for text, width in [("Date", 100), ("Train", 80), ("Route", 120),
                            ("Class", 50), ("PNR", 110), ("Status", 90)]:
            lbl = ctk.CTkLabel(header, text=text, font=ctk.CTkFont(size=11, weight="bold"),
                               text_color="#94a3b8", width=width, anchor="w")
            lbl.pack(side="left", padx=5, pady=5)

        # Rows (most recent first)
        for booking in reversed(bookings):
            self._add_booking_row(booking)

    def _add_booking_row(self, booking):
        row = ctk.CTkFrame(self, fg_color="#0f172a", corner_radius=4)
        row.pack(fill="x", padx=5, pady=1)

        timestamp = booking.get("timestamp", "")[:10]
        train = booking.get("train_number", "")
        route = f"{booking.get('from', '')}-{booking.get('to', '')}"
        cls = booking.get("class", "")
        pnr = booking.get("pnr", "")
        status = booking.get("status", "")

        status_color = "#4ade80" if status == "CONFIRMED" else "#f59e0b"

        for text, width, color in [
            (timestamp, 100, "#cbd5e1"),
            (train, 80, "#cbd5e1"),
            (route, 120, "#cbd5e1"),
            (cls, 50, "#cbd5e1"),
            (pnr, 110, "#60a5fa"),
            (status, 90, status_color),
        ]:
            lbl = ctk.CTkLabel(row, text=text, font=ctk.CTkFont(size=11),
                               text_color=color, width=width, anchor="w")
            lbl.pack(side="left", padx=5, pady=3)

    def _load_bookings(self):
        log_file = os.path.join(LOGS_DIR, "bookings.json")
        if os.path.exists(log_file):
            try:
                with open(log_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return []
        return []
