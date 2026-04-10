from __future__ import annotations

from config.selectors import SELECTORS

from agent.types import ActionStep, AgentDecision, GoalType, PageLabel, PerceptionSnapshot


def build_decision(snapshot: PerceptionSnapshot) -> AgentDecision:
    goal = snapshot.goal
    label = snapshot.page_label

    if goal == GoalType.RECOVER_LOGIN:
        if label == PageLabel.LOGIN:
            return AgentDecision(
                actions=[
                    ActionStep("dismiss_popups", description="Clear overlays"),
                    ActionStep("focus_selector", target=SELECTORS["LOGIN"]["USERNAME_CANDIDATES"][0], description="Focus username"),
                    ActionStep("focus_selector", target=SELECTORS["LOGIN"]["PASSWORD"], description="Focus password"),
                ],
                confidence=0.91,
                expected_label=PageLabel.LOGIN,
                resume_condition="Login form is stable and ready for manual completion or existing waiters.",
                reason="Login page detected with actionable inputs.",
            )
        return AgentDecision(
            actions=[
                ActionStep("dismiss_popups", description="Clear overlays"),
                ActionStep("click_text", value="LOGIN", description="Open login panel"),
            ],
            confidence=0.78,
            expected_label=PageLabel.LOGIN,
            resume_condition="Login form becomes visible.",
            reason="Login flow appears missing; try re-opening login panel.",
        )

    if goal == GoalType.RECOVER_TRAIN_RESULTS:
        search_selector = SELECTORS["SEARCH"]["SEARCH_BUTTON_CANDIDATES"][0]
        return AgentDecision(
            actions=[
                ActionStep("dismiss_popups", description="Clear overlays"),
                ActionStep("click_selector", target=search_selector, description="Retry search"),
                ActionStep("native_click_selector", target=search_selector, description="Native click search button"),
            ],
            confidence=0.86,
            expected_label=PageLabel.TRAIN_RESULTS,
            resume_condition="Train results or Book Now controls appear.",
            reason="Search likely did not fire or button was blocked.",
        )

    if goal == GoalType.RECOVER_SELECTED_TRAIN_ROW:
        return AgentDecision(
            actions=[
                ActionStep("dismiss_popups", description="Clear overlays"),
                ActionStep("press_key", value="27", description="Escape modal"),
                ActionStep("click_text", value="Book Now", description="Try available Book Now control"),
                ActionStep("click_text", value="Refresh", description="Refresh availability if present"),
            ],
            confidence=0.74,
            expected_label=PageLabel.TRAIN_RESULTS,
            resume_condition="Expected train row becomes bookable again.",
            reason="Train results are present but the selected row is blocked or drifted.",
        )

    if goal == GoalType.RECOVER_PASSENGER_FORM:
        return AgentDecision(
            actions=[
                ActionStep("dismiss_popups", description="Clear overlays"),
                ActionStep("click_text", value="Continue", description="Advance if confirmation blocked"),
                ActionStep("click_text", value="Yes", description="Accept intermediate modal"),
                ActionStep("native_click_text", value="Continue", description="Native click continue"),
            ],
            confidence=0.83,
            expected_label=PageLabel.PASSENGER_FORM,
            resume_condition="Passenger form is visible and interactive.",
            reason="Booking transition likely stalled behind a modal or blocked click.",
        )

    if goal == GoalType.RECOVER_REVIEW_OR_PAYMENT_PAGE:
        return AgentDecision(
            actions=[
                ActionStep("dismiss_popups", description="Clear overlays"),
                ActionStep("click_text", value="Continue", description="Advance review flow"),
                ActionStep("click_text", value="Proceed", description="Advance review flow"),
                ActionStep("focus_selector", target=SELECTORS["CAPTCHA"]["INPUT"], description="Focus challenge input"),
            ],
            confidence=0.82,
            expected_label=PageLabel.REVIEW if label != PageLabel.PAYMENT else PageLabel.PAYMENT,
            resume_condition="Review challenge or payment page becomes visible.",
            reason="Review or payment transition appears incomplete.",
        )

    if goal == GoalType.RECOVER_PAYMENT_SELECTION:
        return AgentDecision(
            actions=[
                ActionStep("dismiss_popups", description="Clear overlays"),
                ActionStep("click_selector", target=SELECTORS["PAYMENT"]["BANK_TYPE"], description="Select first payment option"),
                ActionStep("native_click_selector", target=SELECTORS["PAYMENT"]["BANK_TYPE"], description="Native click payment option"),
                ActionStep("click_selector", target=SELECTORS["PAYMENT"]["PAY_BUTTON"], description="Click pay button if already ready"),
            ],
            confidence=0.88,
            expected_label=PageLabel.PAYMENT,
            resume_condition="Payment controls become visible and selectable.",
            reason="Payment page loaded but controls appear blocked or detached.",
        )

    if goal == GoalType.RECOVER_CONFIRMATION:
        return AgentDecision(
            actions=[
                ActionStep("dismiss_popups", description="Clear overlays"),
                ActionStep("click_text", value="Booking History", description="Open confirmation-related view"),
                ActionStep("press_key", value="116", description="Refresh page"),
            ],
            confidence=0.62,
            expected_label=PageLabel.CONFIRMATION,
            resume_condition="Confirmation signals such as PNR become visible.",
            reason="Confirmation extraction failed; try refreshing visible completion state.",
        )

    return AgentDecision(
        actions=[ActionStep("dismiss_popups", description="Clear overlays")],
        confidence=0.5,
        expected_label=PageLabel.UNKNOWN,
        resume_condition="Page becomes stable.",
        reason="Fallback recovery decision.",
    )
