"""
Pre-built JavaScript snippets for instant form manipulation.

Each function is a JS string that can be passed to page.evaluate().
Uses native DOM APIs + Angular change detection triggering for speed.
"""

# Dismiss all popups/modals in one shot
DISMISS_POPUPS = """
() => {
    document.querySelectorAll(
        '[aria-label="Close"], .con-close, .announcement-close, ' +
        '.introjs-skipbutton, .close-btn, .ui-dialog-titlebar-close, ' +
        'button.close, .modal-close'
    ).forEach(el => {
        if (el.offsetParent !== null) el.click();
    });
    // Also close any overlay
    document.querySelectorAll('.ui-widget-overlay, .cdk-overlay-backdrop').forEach(el => {
        el.click();
    });
}
"""

# Fill a PrimeNG autocomplete input and trigger Angular change detection
FILL_AUTOCOMPLETE_INPUT = """
(args) => {
    const [formControlName, value] = args;
    const wrapper = document.querySelector(
        `p-autocomplete[formcontrolname="${formControlName}"]`
    );
    if (!wrapper) return false;
    const input = wrapper.querySelector('input');
    if (!input) return false;

    // Clear and set value
    const setter = Object.getOwnPropertyDescriptor(
        HTMLInputElement.prototype, 'value'
    ).set;
    setter.call(input, value);

    // Trigger Angular change detection
    input.dispatchEvent(new Event('input', {bubbles: true}));
    input.dispatchEvent(new Event('focus', {bubbles: true}));
    input.focus();
    return true;
}
"""

# Fill both station inputs simultaneously
FILL_STATIONS = """
(args) => {
    const [fromCode, toCode] = args;

    function fillStation(formControlName, code) {
        const wrapper = document.querySelector(
            `p-autocomplete[formcontrolname="${formControlName}"]`
        );
        if (!wrapper) return false;
        const input = wrapper.querySelector('input');
        if (!input) return false;
        const setter = Object.getOwnPropertyDescriptor(
            HTMLInputElement.prototype, 'value'
        ).set;
        setter.call(input, code);
        input.dispatchEvent(new Event('input', {bubbles: true}));
        input.dispatchEvent(new Event('focus', {bubbles: true}));
        return true;
    }

    const fromOk = fillStation('origin', fromCode);
    const toOk = fillStation('destination', toCode);
    return {fromOk, toOk};
}
"""

# Set journey date via JS injection
SET_DATE = """
(dateStr) => {
    const input = document.querySelector(
        "p-calendar[formcontrolname='journeyDate'] input"
    ) || document.querySelector("input[placeholder='DD/MM/YYYY *']");

    if (!input) return false;

    const setter = Object.getOwnPropertyDescriptor(
        HTMLInputElement.prototype, 'value'
    ).set;
    setter.call(input, dateStr);
    input.dispatchEvent(new Event('input', {bubbles: true}));
    input.dispatchEvent(new Event('change', {bubbles: true}));
    input.dispatchEvent(new Event('blur', {bubbles: true}));
    return true;
}
"""

# Select PrimeNG dropdown item by text
SELECT_DROPDOWN_ITEM = """
(args) => {
    const [dropdownSelector, itemText] = args;
    const dropdown = document.querySelector(dropdownSelector);
    if (!dropdown) return false;

    // Click trigger to open
    const trigger = dropdown.querySelector('.ui-dropdown-trigger') || dropdown;
    trigger.click();

    // Wait a tick for panel to render
    return new Promise(resolve => {
        setTimeout(() => {
            const items = dropdown.querySelectorAll('.ui-dropdown-item');
            for (const item of items) {
                if (item.textContent.trim().includes(itemText)) {
                    item.click();
                    resolve(true);
                    return;
                }
            }
            resolve(false);
        }, 100);
    });
}
"""

# Rank autocomplete items and return best match index
# IRCTC format: "STATION NAME - CODE" (e.g. "MAU JN - MAU", "BANGARMAU - BGMU")
RANK_AUTOCOMPLETE_ITEMS = """
(args) => {
    const [stationCode, stationName] = args;
    const code = stationCode.trim().toUpperCase();
    const name = (stationName || '').trim().toUpperCase();
    const items = document.querySelectorAll('li.ui-autocomplete-list-item');
    if (!items.length) return -1;

    let bestScore = -1;
    let bestIndex = -1;

    items.forEach((item, idx) => {
        const text = item.textContent.trim().toUpperCase();
        let score = 0;

        // Extract station code from "STATION NAME - CODE" format
        const dashIdx = text.lastIndexOf(' - ');
        const itemCode = dashIdx >= 0 ? text.substring(dashIdx + 3).trim() : '';
        const itemName = dashIdx >= 0 ? text.substring(0, dashIdx).trim() : text;

        // Exact code match (highest priority)
        if (itemCode === code) score = 100;
        // Exact name match
        else if (name && itemName === name) score = 95;
        // Code starts with input
        else if (itemCode.startsWith(code)) score = 85;
        // Name contains input name
        else if (name && itemName.includes(name)) score = 80;
        // Name starts with input code
        else if (itemName.startsWith(code)) score = 70;
        // Anywhere in text (lowest)
        else if (text.includes(code)) score = 50;

        if (score > bestScore) {
            bestScore = score;
            bestIndex = idx;
        }
    });

    return bestIndex;
}
"""

# Click autocomplete item by index
CLICK_AUTOCOMPLETE_ITEM = """
(index) => {
    const items = document.querySelectorAll('li.ui-autocomplete-list-item');
    if (index >= 0 && index < items.length) {
        items[index].click();
        return true;
    }
    return false;
}
"""

# Set all form options in a single evaluation
SET_FORM_OPTIONS = """
(config) => {
    const results = {};

    // Skip loyalty
    try {
        const loyaltySkip = document.querySelector('#lo-3 .ui-radiobutton-box');
        if (loyaltySkip) { loyaltySkip.click(); results.loyalty = true; }
    } catch(e) { results.loyalty = false; }

    // Uncheck auto-upgradation if checked
    try {
        const autoUpgrade = document.querySelector('input#autoUpgradation');
        if (autoUpgrade && autoUpgrade.checked) {
            const label = document.querySelector("label[for='autoUpgradation']");
            if (label) { label.click(); results.autoUpgrade = 'unchecked'; }
        } else {
            results.autoUpgrade = 'already_unchecked';
        }
    } catch(e) { results.autoUpgrade = false; }

    // Check confirm berths if available
    try {
        const confirmBerths = document.querySelector('input#confirmBerths');
        if (confirmBerths && !confirmBerths.checked) {
            const label = document.querySelector("label[for='confirmBerths']");
            if (label) { label.click(); results.confirmBerths = 'checked'; }
        } else {
            results.confirmBerths = 'already_checked_or_absent';
        }
    } catch(e) { results.confirmBerths = false; }

    // Decline insurance
    try {
        const insuranceRadios = document.querySelectorAll(
            'p-radiobutton[formcontrolname="travelInsuranceOpted"] .ui-radiobutton-box'
        );
        // The "No" option is typically the second radio button
        if (insuranceRadios.length >= 2) {
            insuranceRadios[1].click();
            results.insurance = 'declined';
        } else if (insuranceRadios.length === 1) {
            insuranceRadios[0].click();
            results.insurance = 'clicked_only';
        }
    } catch(e) { results.insurance = false; }

    // Fill mobile if needed
    try {
        const mobileInput = document.querySelector('input#mobileNumber');
        if (mobileInput && config.mobile && mobileInput.value.length < 10) {
            const setter = Object.getOwnPropertyDescriptor(
                HTMLInputElement.prototype, 'value'
            ).set;
            setter.call(mobileInput, config.mobile);
            mobileInput.dispatchEvent(new Event('input', {bubbles: true}));
            results.mobile = 'filled';
        } else {
            results.mobile = 'already_filled';
        }
    } catch(e) { results.mobile = false; }

    return results;
}
"""

# Select payment type radio button
SELECT_PAYMENT_TYPE = """
(paymentMode) => {
    const radioButtons = document.querySelectorAll(
        "p-radiobutton[name='paymentMode'] .ui-radiobutton-box"
    );
    if (!radioButtons.length) return false;

    // UPI is typically index 1, Card is index 2
    const modeIndex = paymentMode === 'UPI' ? 1 : paymentMode === 'CARD' ? 2 : 0;
    if (modeIndex < radioButtons.length) {
        radioButtons[modeIndex].click();
        return true;
    }

    // Fallback: try text-based selection
    const allRadios = document.querySelectorAll('p-radiobutton');
    for (const radio of allRadios) {
        if (radio.textContent.toUpperCase().includes(paymentMode)) {
            const box = radio.querySelector('.ui-radiobutton-box');
            if (box) { box.click(); return true; }
        }
    }
    return false;
}
"""

# Set berth preference for a passenger row
SET_BERTH_PREFERENCE = """
(args) => {
    const [rowIndex, berthValue] = args;
    const selects = document.querySelectorAll(
        'select[formcontrolname="passengerBerthChoice"]'
    );
    if (rowIndex < selects.length && berthValue) {
        selects[rowIndex].value = berthValue;
        selects[rowIndex].dispatchEvent(new Event('change', {bubbles: true}));
        return true;
    }
    return false;
}
"""

# Set food preference for a passenger row
SET_FOOD_PREFERENCE = """
(args) => {
    const [rowIndex, foodValue] = args;
    const selects = document.querySelectorAll(
        'select[formcontrolname="passengerFoodChoice"]'
    );
    if (rowIndex < selects.length && foodValue) {
        for (const opt of selects[rowIndex].options) {
            if (opt.textContent.trim().toUpperCase().includes(foodValue.toUpperCase())) {
                selects[rowIndex].value = opt.value;
                selects[rowIndex].dispatchEvent(new Event('change', {bubbles: true}));
                return true;
            }
        }
    }
    return false;
}
"""

# Extract PNR from confirmation page
EXTRACT_PNR = """
() => {
    const body = document.body.innerText || '';
    const match = body.match(/PNR\\s*(?:No\\.?|Number)?[:\\s]*(\\d{10})/i);
    return match ? match[1] : null;
}
"""

# Check if passenger form is loaded
CHECK_PASSENGER_FORM = """
() => {
    const autocomplete = document.querySelector(
        'p-autocomplete[formcontrolname="passengerName"]'
    );
    const component = document.querySelector('app-passenger');
    return !!(autocomplete || component);
}
"""

# Get count of passenger autocomplete fields
GET_PASSENGER_COUNT = """
() => {
    return document.querySelectorAll(
        'p-autocomplete[formcontrolname="passengerName"]'
    ).length;
}
"""

# Select a passenger from the master-list autocomplete for a specific row.
SELECT_PASSENGER_FROM_MASTER_LIST = """
(args) => {
    const [rowIndex, passengerName] = args;
    const target = String(passengerName || '').trim().toUpperCase();
    if (!target) return Promise.resolve({ok: false, reason: 'empty passenger name'});

    const wrappers = document.querySelectorAll(
        'p-autocomplete[formcontrolname="passengerName"]'
    );
    const wrapper = wrappers[rowIndex];
    if (!wrapper) return Promise.resolve({ok: false, reason: 'row not found'});

    const input = wrapper.querySelector('input');
    if (!input) return Promise.resolve({ok: false, reason: 'input not found'});

    const panelId = input.getAttribute('aria-controls');
    const originalReadonly = input.hasAttribute('readonly');

    const setter = Object.getOwnPropertyDescriptor(
        HTMLInputElement.prototype, 'value'
    ).set;

    // PrimeNG sometimes renders this input readonly until interaction starts.
    if (originalReadonly) input.removeAttribute('readonly');

    input.focus();
    input.click();
    setter.call(input, '');
    input.dispatchEvent(new Event('input', {bubbles: true}));

    const searchText = target.split(/\\s+/)[0] || target;
    setter.call(input, searchText);
    input.dispatchEvent(new Event('input', {bubbles: true}));
    input.dispatchEvent(new KeyboardEvent('keyup', {key: searchText.slice(-1), bubbles: true}));
    input.dispatchEvent(new KeyboardEvent('keydown', {key: 'ArrowDown', bubbles: true}));

    function normalize(text) {
        return String(text || '').toUpperCase().replace(/\\s+/g, ' ').trim();
    }

    function scoreItem(text) {
        const value = normalize(text);
        if (!value) return -1;
        if (value === target) return 200;
        if (value.startsWith(target)) return 160;
        if (value.includes(target)) return 130;

        const tokens = target.split(' ').filter(Boolean);
        let matches = 0;
        for (const token of tokens) {
            if (value.includes(token)) matches += 1;
        }
        return matches ? 80 + matches * 10 : -1;
    }

    function getItems() {
        const panel = panelId ? document.getElementById(panelId) : null;
        let items = [];
        if (panel) {
            items = Array.from(panel.querySelectorAll('li, .ui-autocomplete-list-item'));
        }
        if (!items.length) {
            items = Array.from(document.querySelectorAll(
                '.ui-autocomplete-panel li, .ui-autocomplete-panel .ui-autocomplete-list-item'
            ));
        }
        return items.filter(item => {
            const style = window.getComputedStyle(item);
            return style.display !== 'none' && style.visibility !== 'hidden';
        });
    }

    return new Promise(resolve => {
        const started = Date.now();

        const tick = () => {
            const items = getItems();
            let best = null;
            let bestScore = -1;

            for (const item of items) {
                const text = normalize(item.textContent);
                const score = scoreItem(text);
                if (score > bestScore) {
                    best = item;
                    bestScore = score;
                }
            }

            if (best && bestScore >= 90) {
                best.click();
                if (originalReadonly) input.setAttribute('readonly', '');
                resolve({
                    ok: true,
                    selectedText: normalize(best.textContent),
                    score: bestScore,
                    panelId
                });
                return;
            }

            if (Date.now() - started > 2000) {
                if (originalReadonly) input.setAttribute('readonly', '');
                resolve({
                    ok: false,
                    reason: 'matching master-list item not found',
                    panelId,
                    itemTexts: items.slice(0, 8).map(item => normalize(item.textContent))
                });
                return;
            }

            setTimeout(tick, 75);
        };

        setTimeout(tick, 75);
    });
}
"""

# Find train row by number and return its container index
# Structure: div.bull-back.border-all > app-train-avl-enq > ...train content...
FIND_TRAIN_ROW = """
(trainNumber) => {
    const num = String(trainNumber).trim();

    // Each train is in a .bull-back.border-all wrapper (parent of app-train-avl-enq)
    const rows = document.querySelectorAll('.form-group.no-pad.bull-back.border-all');
    if (rows.length > 0) {
        for (let i = 0; i < rows.length; i++) {
            if (rows[i].textContent.includes('(' + num + ')')) return i;
        }
    }

    // Fallback: try each app-train-avl-enq component directly
    const components = document.querySelectorAll('app-train-avl-enq');
    if (components.length > 0) {
        for (let i = 0; i < components.length; i++) {
            if (components[i].textContent.includes('(' + num + ')')) return i;
        }
    }

    // Last fallback: any element with the OTHER DATES button id
    const otherDatesBtn = document.querySelector('#T_' + num);
    if (otherDatesBtn) {
        // Find which row index it belongs to
        const allRows = document.querySelectorAll('.bull-back.border-all');
        for (let i = 0; i < allRows.length; i++) {
            if (allRows[i].contains(otherDatesBtn)) return i;
        }
        return 0;
    }

    return -1;
}
"""

# Click date cell in availability calendar
CLICK_DATE_CELL = """
(dateLabels) => {
    const cells = document.querySelectorAll('div.ui-state-default, td.ui-state-default');
    for (const cell of cells) {
        const txt = cell.textContent.trim();
        for (const label of dateLabels) {
            if (txt.includes(label)) {
                cell.click();
                return txt;
            }
        }
    }
    return null;
}
"""
