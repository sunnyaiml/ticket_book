from __future__ import annotations

from dataclasses import dataclass, field
from time import time


@dataclass
class PassengerFieldSet:
    row_index: int
    autocomplete_selector: str
    confirmed_visible: bool = False


@dataclass
class BookingPlaybook:
    # EX-1: Book Now
    book_now_selector: str = ""
    book_now_x: float = 0.0
    book_now_y: float = 0.0
    book_now_confirmed: bool = False
    train_row_index: int = 0

    # EX-3: Passengers
    passenger_count: int = 0
    passenger_fields: list[PassengerFieldSet] = field(default_factory=list)

    # EX-5: Continue
    continue_selector: str = ""

    # Timing / traceability
    tatkal_epoch_ms: int = 0
    playbook_built_at: float = 0.0

    def mark_built(self):
        self.playbook_built_at = time()

    def is_ready_for_ex1(self) -> bool:
        return (
            self.book_now_confirmed
            and bool(self.book_now_selector)
            and self.book_now_x > 0
            and self.book_now_y > 0
        )
