from __future__ import annotations

from config.selectors import SELECTORS
from utils.helpers import take_screenshot

from agent.native_windows import get_foreground_window_bounds
from agent.types import GoalType, PageLabel, PerceptionSnapshot


LABEL_CHECKS = {
    PageLabel.LOGIN: [
        SELECTORS["LOGIN"]["PASSWORD"],
        SELECTORS["LOGIN"]["USERNAME_CANDIDATES"][0],
    ],
    PageLabel.TRAIN_RESULTS: [
        SELECTORS["TRAINS"]["TRAIN_COMPONENT"],
        SELECTORS["TRAINS"]["BOOK_NOW_CANDIDATES"][0],
    ],
    PageLabel.PASSENGER_FORM: [
        SELECTORS["PASSENGER"]["PASSENGER_COMPONENT"],
        SELECTORS["PASSENGER"]["NAME_AUTOCOMPLETE"],
    ],
    PageLabel.REVIEW: [
        SELECTORS["CAPTCHA"]["INPUT"],
        SELECTORS["BUTTONS"]["CONTINUE_CANDIDATES"][0],
    ],
    PageLabel.PAYMENT: [
        SELECTORS["PAYMENT"]["PAY_TYPE_CONTAINER"],
        SELECTORS["PAYMENT"]["BANK_TYPE"],
    ],
    PageLabel.CONFIRMATION: [
        'text=PNR',
        'text=Booking Confirmed',
    ],
}


def _classify_label(visible: dict[str, bool], body_text: str) -> PageLabel:
    body_upper = (body_text or "").upper()

    if visible.get(SELECTORS["PAYMENT"]["PAY_TYPE_CONTAINER"]) or visible.get(SELECTORS["PAYMENT"]["BANK_TYPE"]):
        return PageLabel.PAYMENT
    if visible.get(SELECTORS["PASSENGER"]["PASSENGER_COMPONENT"]) or visible.get(SELECTORS["PASSENGER"]["NAME_AUTOCOMPLETE"]):
        return PageLabel.PASSENGER_FORM
    if visible.get(SELECTORS["CAPTCHA"]["INPUT"]) or "CAPTCHA" in body_upper or "AADHAAR" in body_upper:
        return PageLabel.REVIEW
    if visible.get(SELECTORS["LOGIN"]["PASSWORD"]) or visible.get(SELECTORS["LOGIN"]["USERNAME_CANDIDATES"][0]):
        return PageLabel.LOGIN
    if visible.get(SELECTORS["TRAINS"]["TRAIN_COMPONENT"]) or "BOOK NOW" in body_upper:
        return PageLabel.TRAIN_RESULTS
    if "PNR" in body_upper or "BOOKING CONFIRMED" in body_upper or "TICKET DETAILS" in body_upper:
        return PageLabel.CONFIRMATION
    return PageLabel.UNKNOWN


def _is_sensitive(page_label: PageLabel, body_text: str, visible: dict[str, bool]) -> bool:
    if page_label in {PageLabel.LOGIN, PageLabel.PAYMENT, PageLabel.REVIEW}:
        return True
    body_upper = (body_text or "").upper()
    if "OTP" in body_upper or visible.get(SELECTORS["LOGIN"]["PASSWORD"]):
        return True
    return False


async def capture_snapshot(page, phase: str, goal: GoalType, config) -> PerceptionSnapshot:
    visible: dict[str, bool] = {}
    for selectors in LABEL_CHECKS.values():
        for selector in selectors:
            if selector in visible:
                continue
            try:
                visible[selector] = await page.locator(selector).first.is_visible()
            except Exception:
                visible[selector] = False

    url = page.url
    try:
        title = await page.title()
    except Exception:
        title = ""

    try:
        body_text = await page.evaluate(
            "() => (document.body && document.body.innerText ? document.body.innerText : '').slice(0, 5000)"
        )
    except Exception:
        body_text = ""

    label = _classify_label(visible, body_text)
    challenge_detected = label in {PageLabel.REVIEW, PageLabel.PAYMENT} and ("OTP" in body_text.upper() or "CAPTCHA" in body_text.upper())

    screenshot_path = None
    if config.get("AGENT", {}).get("save_takeover_screenshots", True) and not _is_sensitive(label, body_text, visible):
        screenshot_path = await take_screenshot(page, f"agent-{phase}-{goal.value}")

    window_bounds = get_foreground_window_bounds()
    bounds_payload = None
    if window_bounds:
        bounds_payload = {
            "left": window_bounds.left,
            "top": window_bounds.top,
            "right": window_bounds.right,
            "bottom": window_bounds.bottom,
            "title": window_bounds.title,
        }

    try:
        metrics = await page.evaluate(
            "() => ({screenX: window.screenX, screenY: window.screenY, outerWidth: window.outerWidth, outerHeight: window.outerHeight, innerWidth: window.innerWidth, innerHeight: window.innerHeight, devicePixelRatio: window.devicePixelRatio})"
        )
    except Exception:
        metrics = {}

    return PerceptionSnapshot(
        phase=phase,
        goal=goal,
        url=url,
        title=title,
        page_label=label,
        body_text=body_text,
        visible_selectors=visible,
        screenshot_path=screenshot_path,
        window_bounds=bounds_payload,
        challenge_detected=challenge_detected,
        metrics=metrics,
    )
