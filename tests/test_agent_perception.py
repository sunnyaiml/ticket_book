from agent.perception import _classify_label, _is_sensitive
from agent.types import PageLabel
from config.selectors import SELECTORS


def test_classify_payment_page_from_visible_selectors():
    visible = {
        SELECTORS["PAYMENT"]["PAY_TYPE_CONTAINER"]: True,
        SELECTORS["PAYMENT"]["BANK_TYPE"]: False,
    }
    label = _classify_label(visible, "Choose payment mode")
    assert label == PageLabel.PAYMENT


def test_classify_review_page_from_body_text():
    label = _classify_label({}, "Please enter CAPTCHA and Aadhaar OTP to continue")
    assert label == PageLabel.REVIEW


def test_sensitive_pages_disable_takeover_screenshots():
    assert _is_sensitive(PageLabel.LOGIN, "", {})
    assert _is_sensitive(PageLabel.PAYMENT, "", {})
    assert _is_sensitive(PageLabel.REVIEW, "OTP required", {})
    assert not _is_sensitive(PageLabel.TRAIN_RESULTS, "BOOK NOW", {})
