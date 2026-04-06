"""
Centralized DOM selectors for IRCTC website.
Validated against irctc_selectors.md (live-verified) and example HTMLs from the live site.

NEVER use _ngcontent-* attributes - they change between Angular builds.

Selector lists are ordered: live-verified selector from irctc_selectors.md comes FIRST,
followed by older fallback selectors. Use selector_resolver from speedcore to
dynamically resolve the first matching visible element.
"""

SELECTORS = {
    # ==================== HEADER / LOGIN ====================
    "LOGIN": {
        "LOGIN_LINK_CANDIDATES": [
            "a.search_btn.loginText",
            ".loginText",
            "a.loginText",
            "li a:has-text('LOGIN')",
            "a:has-text('LOGIN')",
        ],
        "LOGIN_LINK_JS": (
            "() => {"
            "  const anchors = Array.from(document.querySelectorAll('a'));"
            "  const visible = anchors.filter(a => {"
            "    const r = a.getBoundingClientRect();"
            "    return a.innerText.trim().toUpperCase() === 'LOGIN'"
            "      && r.width > 0 && r.height > 0"
            "      && getComputedStyle(a).visibility !== 'hidden'"
            "      && getComputedStyle(a).display !== 'none';"
            "  });"
            "  return visible.length ? visible[0].click() || true : false;"
            "}"
        ),
        "LOGGED_IN_SIGNALS": ["WELCOME,", "MY ACCOUNT", "LOGOUT"],
        "LOGGED_IN_CANDIDATES": [
            'a:has-text("LOGOUT")',
            'button:has-text("LOGOUT")',
            'a:has-text("MY ACCOUNT")',
            'a:has-text("WELCOME")',
        ],
        "LOGGED_OUT_CANDIDATES": [
            'a:has-text("LOGIN / REGISTER")',
            'a:has-text("LOGIN")',
            ".loginText",
            "a.loginText",
        ],
        "USERNAME_CANDIDATES": [
            "input[formcontrolname='userName']",
            'input[formcontrolname="userid"]',
        ],
        "PASSWORD": 'input[formcontrolname="password"]',
        "LOGIN_SUBMIT_CANDIDATES": [
            "button.search_btn.login_btn",
            'button[type="submit"]',
        ],
        "WELCOME_TEXT": "text=Welcome",
    },

    # ==================== JOURNEY SEARCH FORM ====================
    "SEARCH": {
        "ORIGIN_AUTOCOMPLETE": 'p-autocomplete[formcontrolname="origin"]',
        "DESTINATION_AUTOCOMPLETE": 'p-autocomplete[formcontrolname="destination"]',
        "ORIGIN_INPUT_CANDIDATES": [
            "input[aria-label='Enter From station. Input is Mandatory.']",
            'p-autocomplete[formcontrolname="origin"] .ui-autocomplete-input',
            ".ui-autocomplete-input",
        ],
        "DESTINATION_INPUT_CANDIDATES": [
            "input[aria-label='Enter To station. Input is Mandatory.']",
            'p-autocomplete[formcontrolname="destination"] .ui-autocomplete-input',
        ],
        "AUTOCOMPLETE_INPUT": ".ui-autocomplete-input",
        "AUTOCOMPLETE_PANEL": ".ui-autocomplete-panel",
        "AUTOCOMPLETE_ITEMS": "li.ui-autocomplete-list-item",
        "DATE_INPUT_CANDIDATES": [
            "input[placeholder='DD/MM/YYYY *']",
            'p-calendar[formcontrolname="journeyDate"] input',
        ],
        "DATE_PICKER": 'p-calendar[formcontrolname="journeyDate"]',
        "DATE_INPUT": 'p-calendar[formcontrolname="journeyDate"] input',
        "CLASS_DROPDOWN": 'p-dropdown[formcontrolname="journeyClass"]',
        "QUOTA_DROPDOWN": 'p-dropdown[formcontrolname="journeyQuota"]',
        "DROPDOWN_TRIGGER": ".ui-dropdown-trigger",
        "DROPDOWN_ITEM": ".ui-dropdown-item",
        "FLEX_DATE_CHECKBOX": 'input[formcontrolname="dateSpecific"]',
        "SEARCH_BUTTON_CANDIDATES": [
            "button.search_btn.train_Search",
            'button[type="submit"].train_Search',
        ],
        "SEARCH_BUTTON": 'button[type="submit"].train_Search',
    },

    # ==================== TRAIN LIST ====================
    "TRAINS": {
        "TRAIN_COMPONENT": "app-train-avl-enq, app-train-list, app-trainbtwnstns, .bull-back",
        "TRAIN_HEADING": ".train-heading",
        "DATE_CELL": "div.ui-state-default",
        "CLASS_TAB_CANDIDATES": [
            ".ui-tabmenuitem",
            ".ui-tabmenuitem .ui-menuitem-link",
            ".ui-tabmenuitem .ui-menuitem-text",
            "div.pre-book-cache",
            ".pre-avl",
        ],
        "CLASS_TAB": ".pre-avl",
        "BOOK_NOW_CANDIDATES": [
            "button.btnDefault.train_Search.ng-star-inserted",
            'button:has-text("Book Now")',
        ],
        "BOOK_NOW_BUTTON": 'button:has-text("Book Now")',
        "CONFIRM_YES": "button.ui-button-success",
        "BOOK_NOW_DISABLED": "button.disable-book",
        "REFRESH_BUTTON": 'button:has-text("Refresh")',
    },

    # ==================== PASSENGER DETAILS ====================
    "PASSENGER": {
        "PASSENGER_COMPONENT": "app-passenger",
        "NAME_AUTOCOMPLETE": 'p-autocomplete[formcontrolname="passengerName"]',
        "NAME_INPUT_CANDIDATES": [
            "input[placeholder='Passenger Name']",
            'p-autocomplete[formcontrolname="passengerName"] .ui-autocomplete-input',
            ".ui-autocomplete-input",
        ],
        "NAME_INPUT": 'p-autocomplete[formcontrolname="passengerName"] .ui-autocomplete-input',
        "AGE_INPUT": 'input[formcontrolname="passengerAge"]',
        "GENDER_CANDIDATES": [
            "select.form-control",
            'input[formcontrolname="passengerGender"]',
        ],
        "GENDER_INPUT": 'input[formcontrolname="passengerGender"]',
        "BERTH_SELECT": 'select[formcontrolname="passengerBerthChoice"]',
        "FOOD_SELECT": 'select[formcontrolname="passengerFoodChoice"]',
        "ID_CARD_SELECT": 'select[formcontrolname="passengerCardType"]',
        "REMOVE_PASSENGER": ".fa-remove",
        "ADD_PASSENGER_CANDIDATES": [
            "a.add-passenger-link",
            'a:has-text("+ Add Passenger")',
        ],
        "ADD_PASSENGER": 'a:has-text("+ Add Passenger")',
    },

    # ==================== LOYALTY ====================
    "LOYALTY": {
        "SKIP_RADIO": "#lo-3",
        "RADIO_BOX": ".ui-radiobutton-box",
    },

    # ==================== CONTACT DETAILS ====================
    "CONTACT": {
        "MOBILE_INPUT": "input#mobileNumber",
        "GST_INPUT": "input#gstin-number",
    },

    # ==================== BOOKING OPTIONS ====================
    "BOOKING_OPTIONS": {
        "AUTO_UPGRADE_CANDIDATES": [
            "label[for='autoUpgradation']",
            "input#autoUpgradation",
        ],
        "AUTO_UPGRADE_CHECKBOX": "input#autoUpgradation",
        "CONFIRM_BERTHS": "label[for='confirmBerths']",
        "CONFIRM_BERTHS_INPUT": "input#confirmBerths",
        "TRAVEL_INSURANCE_NO": 'p-radiobutton[formcontrolname="travelInsuranceOpted"] .ui-radiobutton-box',
        "PAYMENT_UPI_CANDIDATES": [
            "p-radiobutton[name='paymentMode'] .ui-radiobutton-box",
            'p-radiobutton:has-text("UPI") .ui-radiobutton-box',
            'p-radiobutton:has-text("BHIM") .ui-radiobutton-box',
            "p-radiobutton#2 .ui-radiobutton-box",
        ],
        "PAYMENT_TYPE_UPI": "p-radiobutton#2 .ui-radiobutton-box",
        "PAYMENT_TYPE_CARD": "p-radiobutton#3 .ui-radiobutton-box",
    },

    # ==================== CAPTCHA (Review Page) ====================
    "CAPTCHA": {
        "CONTAINER": ".captcha_mainDeiv",
        "IMAGE": "img.captcha-img",
        "INPUT": "input#captcha",
        "REFRESH": 'a[aria-label="Click to refresh Captcha"]',
    },

    # ==================== PAYMENT PAGE ====================
    "PAYMENT": {
        "PAY_TYPE_CONTAINER": "#pay-type",
        "BANK_TYPE": ".bank-type",
        "BANK_TYPE_ACTIVE": ".bank-type-active",
        "BANK_SELECTION": "app-bank",
        "BANK_CHECKED": ".fa-check-circle.bank-checked",
        "PAY_BUTTON": 'button:has-text("Pay")',
    },

    # ==================== COMMON BUTTONS ====================
    "BUTTONS": {
        "CONTINUE_CANDIDATES": [
            "button.train_Search.on-m-width",
            'button:has-text("Continue")',
            "button.btnDefault.train_Search",
            'button[type="submit"].btnDefault.train_Search',
        ],
        "CONTINUE": 'button[type="submit"].btnDefault.train_Search',
        "BACK": 'button[type="button"].btnDefault:has-text("Back")',
    },

    # ==================== BERTH VALUES ====================
    "BERTH_VALUES": {
        "Lower": "LB",
        "Middle": "MB",
        "Upper": "UB",
        "Side Lower": "SL",
        "Side Upper": "SU",
        "No Preference": "",
    },
}
