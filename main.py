"""
IRCTC Tatkal Booking v3.0 - Sub-60-Second Booking System

Two-stage architecture:
  Stage 1 (PREWARM): Browser launch, login, form fill, train select, time sync
  Stage 2 (EXECUTE): Precision Book Now click, passenger fill, payment

Run: python main.py
"""
import sys
import os

# Ensure project root is in path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from gui.app import IRCTCApp


def main():
    app = IRCTCApp()
    app.mainloop()


if __name__ == "__main__":
    main()
