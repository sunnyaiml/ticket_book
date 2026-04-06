"""
Thread-safe event bus for decoupling phases from GUI.

Event types:
  - log: message, level
  - phase_change: stage, phase, status
  - state_change: old_state, new_state
  - human_wait: action, message
  - human_done: (no data)
  - timer_tick: remaining_ms
  - error: message, exception
  - timing: phase, elapsed_ms
"""
import threading
from collections import defaultdict


class EventBus:
    def __init__(self):
        self._subscribers = defaultdict(list)
        self._lock = threading.Lock()

    def subscribe(self, event_type: str, callback):
        with self._lock:
            self._subscribers[event_type].append(callback)

    def unsubscribe(self, event_type: str, callback):
        with self._lock:
            try:
                self._subscribers[event_type].remove(callback)
            except ValueError:
                pass

    def emit(self, event_type: str, **data):
        with self._lock:
            subscribers = list(self._subscribers[event_type])
        for cb in subscribers:
            try:
                cb(**data)
            except Exception:
                pass
