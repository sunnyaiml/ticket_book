"""
Two-row phase progress display.
Row 1: Prewarm phases (PW1-PW6)
Row 2: Execute phases (EX1-EX8)
"""
import customtkinter as ctk


PREWARM_PHASES = [
    ("PW1", "Browser"),
    ("PW2", "Login"),
    ("PW3", "Search"),
    ("PW4", "Train"),
    ("PW5", "Sync"),
    ("PW6", "Standby"),
]

EXECUTE_PHASES = [
    ("EX1", "Book"),
    ("EX2", "Load"),
    ("EX3", "Pax"),
    ("EX4", "Opts"),
    ("EX5", "Submit"),
    ("EX6", "CAPTCHA"),
    ("EX7", "Pay"),
    ("EX8", "Confirm"),
]


class PhaseProgressFrame(ctk.CTkFrame):
    def __init__(self, parent):
        super().__init__(parent, fg_color="#0f172a")
        self._phase_labels = {}

        # Prewarm row
        pw_frame = ctk.CTkFrame(self, fg_color="transparent")
        pw_frame.pack(fill="x", padx=10, pady=(5, 2))

        pw_title = ctk.CTkLabel(pw_frame, text="PREWARM", font=ctk.CTkFont(size=10),
                                text_color="#64748b", width=60)
        pw_title.pack(side="left")

        for phase_id, label in PREWARM_PHASES:
            lbl = ctk.CTkLabel(
                pw_frame, text=label, font=ctk.CTkFont(size=11),
                fg_color="#1e293b", corner_radius=4,
                text_color="#64748b", width=65, height=26,
            )
            lbl.pack(side="left", padx=2)
            self._phase_labels[("prewarm", phase_id)] = lbl

        # Execute row
        ex_frame = ctk.CTkFrame(self, fg_color="transparent")
        ex_frame.pack(fill="x", padx=10, pady=(2, 5))

        ex_title = ctk.CTkLabel(ex_frame, text="EXECUTE", font=ctk.CTkFont(size=10),
                                text_color="#64748b", width=60)
        ex_title.pack(side="left")

        for phase_id, label in EXECUTE_PHASES:
            lbl = ctk.CTkLabel(
                ex_frame, text=label, font=ctk.CTkFont(size=11),
                fg_color="#1e293b", corner_radius=4,
                text_color="#64748b", width=65, height=26,
            )
            lbl.pack(side="left", padx=2)
            self._phase_labels[("execute", phase_id)] = lbl

    def update_phase(self, stage, phase, status):
        key = (stage, phase)
        if key not in self._phase_labels:
            return

        lbl = self._phase_labels[key]
        if status == "in_progress":
            lbl.configure(fg_color="#92400e", text_color="#fbbf24")
        elif status == "done":
            lbl.configure(fg_color="#166534", text_color="#4ade80")
        elif status == "error":
            lbl.configure(fg_color="#991b1b", text_color="#f87171")
        else:
            lbl.configure(fg_color="#1e293b", text_color="#64748b")

    def reset(self):
        for lbl in self._phase_labels.values():
            lbl.configure(fg_color="#1e293b", text_color="#64748b")
