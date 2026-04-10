from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class GoalType(str, Enum):
    RECOVER_LOGIN = "recover_login"
    RECOVER_TRAIN_RESULTS = "recover_train_results"
    RECOVER_SELECTED_TRAIN_ROW = "recover_selected_train_row"
    RECOVER_PASSENGER_FORM = "recover_passenger_form"
    RECOVER_REVIEW_OR_PAYMENT_PAGE = "recover_review_or_payment_page"
    RECOVER_PAYMENT_SELECTION = "recover_payment_selection"
    RECOVER_CONFIRMATION = "recover_confirmation"


class PageLabel(str, Enum):
    LOGIN = "login"
    TRAIN_RESULTS = "train_results"
    PASSENGER_FORM = "passenger_form"
    REVIEW = "review"
    PAYMENT = "payment"
    CONFIRMATION = "confirmation"
    UNKNOWN = "unknown"


@dataclass
class ActionStep:
    kind: str
    target: str | None = None
    value: str | None = None
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentDecision:
    actions: list[ActionStep]
    confidence: float
    expected_label: PageLabel
    resume_condition: str
    reason: str


@dataclass
class PerceptionSnapshot:
    phase: str
    goal: GoalType
    url: str
    title: str
    page_label: PageLabel
    body_text: str
    visible_selectors: dict[str, bool]
    screenshot_path: str | None = None
    window_bounds: dict[str, int] | None = None
    challenge_detected: bool = False
    metrics: dict[str, Any] = field(default_factory=dict)
