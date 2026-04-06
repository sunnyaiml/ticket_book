"""
Floating always-on-top DONE button for human interaction points.
Shows context message and large green DONE button.
"""
import customtkinter as ctk


class HumanDoneOverlay(ctk.CTkToplevel):
    def __init__(self, parent, done_callback):
        super().__init__(parent)
        self.done_callback = done_callback

        self.title("Action Required")
        self.geometry("380x180+100+600")
        self.attributes("-topmost", True)
        self.resizable(False, False)

        self.configure(fg_color="#1a1a2e")

        self.message_label = ctk.CTkLabel(
            self,
            text="",
            font=ctk.CTkFont(size=13),
            text_color="#e0e0e0",
            wraplength=340,
            justify="center",
        )
        self.message_label.pack(pady=(15, 10), padx=20)

        self.done_btn = ctk.CTkButton(
            self,
            text="  I'M DONE  ",
            font=ctk.CTkFont(size=16, weight="bold"),
            fg_color="#22c55e",
            hover_color="#16a34a",
            text_color="white",
            height=50,
            corner_radius=10,
            command=self._on_done,
        )
        self.done_btn.pack(pady=(5, 15), padx=30, fill="x")

        self.withdraw()

    def show(self, message):
        self.message_label.configure(text=message)
        self.deiconify()
        self.lift()
        self.focus_force()

    def hide(self):
        self.withdraw()

    def _on_done(self):
        self.hide()
        if self.done_callback:
            self.done_callback()
