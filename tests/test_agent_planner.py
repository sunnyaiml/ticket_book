from agent.planner import build_decision
from agent.types import GoalType, PageLabel, PerceptionSnapshot


def make_snapshot(goal, label):
    return PerceptionSnapshot(
        phase="EX7",
        goal=goal,
        url="https://www.irctc.co.in",
        title="IRCTC",
        page_label=label,
        body_text="",
        visible_selectors={},
        screenshot_path=None,
        window_bounds=None,
        challenge_detected=False,
        metrics={},
    )


def test_planner_prefers_payment_controls_for_payment_recovery():
    decision = build_decision(make_snapshot(GoalType.RECOVER_PAYMENT_SELECTION, PageLabel.PAYMENT))
    assert decision.expected_label == PageLabel.PAYMENT
    assert decision.confidence >= 0.88
    assert decision.actions[0].kind == "dismiss_popups"
    assert any(action.kind == "click_selector" for action in decision.actions)


def test_planner_focuses_login_inputs_for_login_recovery():
    decision = build_decision(make_snapshot(GoalType.RECOVER_LOGIN, PageLabel.LOGIN))
    assert decision.expected_label == PageLabel.LOGIN
    assert decision.actions[1].kind == "focus_selector"
