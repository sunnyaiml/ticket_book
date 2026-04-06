"""
Test JS selectors against saved IRCTC HTML (scearch_train.html).
Validates FIND_TRAIN_ROW, class tab selectors, Book Now selectors, etc.

Usage: python tests/test_selectors.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from playwright.async_api import async_playwright
from speedcore.js_injector import FIND_TRAIN_ROW


HTML_FILE = os.path.join(os.path.dirname(__file__), "..", "scearch_train.html")


async def run_tests():
    if not os.path.exists(HTML_FILE):
        print(f"ERROR: {HTML_FILE} not found")
        return

    file_url = "file:///" + os.path.abspath(HTML_FILE).replace("\\", "/")
    print(f"Loading: {file_url}\n")

    pw = await async_playwright().start()
    browser = await pw.chromium.launch(headless=True)
    page = await browser.new_page()
    await page.goto(file_url, wait_until="domcontentloaded")

    # === Test 1: Debug selector availability ===
    print("=" * 60)
    print("SELECTOR DEBUG")
    print("=" * 60)

    debug_js = """
    () => {
        const results = {};

        // Check container selectors
        results['app-train-avl-enq count'] =
            document.querySelectorAll('app-train-avl-enq').length;
        results['.bull-back.border-all count'] =
            document.querySelectorAll('.bull-back.border-all').length;
        results['.form-group.no-pad.bull-back.border-all count'] =
            document.querySelectorAll('.form-group.no-pad.bull-back.border-all').length;
        results['.form-group.no-pad.col-xs-12.bull-back.border-all count'] =
            document.querySelectorAll('.form-group.no-pad.col-xs-12.bull-back.border-all').length;

        // Check train headings
        const headings = document.querySelectorAll('.train-heading strong');
        results['train headings'] = Array.from(headings).map(h => h.textContent.trim());

        // Check class tabs
        const tabs = document.querySelectorAll('.pre-avl');
        results['pre-avl tabs total'] = tabs.length;
        results['pre-avl texts'] = Array.from(tabs).map(
            t => t.querySelector('strong')?.textContent?.trim() || t.textContent.trim().substring(0, 30)
        );

        // Check Book Now buttons
        const bookBtns = document.querySelectorAll('button.btnDefault.train_Search');
        results['Book Now buttons'] = bookBtns.length;
        results['Book Now texts'] = Array.from(bookBtns).map(b => b.textContent.trim());

        // Check OTHER DATES buttons with IDs
        const otherDateBtns = document.querySelectorAll('button[id^="T_"]');
        results['OTHER DATES buttons'] = Array.from(otherDateBtns).map(
            b => ({id: b.id, text: b.textContent.trim()})
        );

        // Check row wrappers contain train text
        const rows = document.querySelectorAll('.form-group.no-pad.bull-back.border-all');
        results['row wrapper texts'] = Array.from(rows).map(
            r => r.querySelector('.train-heading strong')?.textContent?.trim() || 'NO HEADING'
        );

        return results;
    }
    """
    debug = await page.evaluate(debug_js)
    for key, val in debug.items():
        print(f"  {key}: {val}")

    # === Test 2: FIND_TRAIN_ROW ===
    print("\n" + "=" * 60)
    print("FIND_TRAIN_ROW TESTS")
    print("=" * 60)

    test_cases = [
        ("15017", 0, "LTT GKP EXPRESS"),
        ("11059", 1, "CHHAPRA EXPRESS"),
        ("01027", 2, "DR GORAKHPUR SPL"),
        ("99999", -1, "non-existent train"),
    ]

    all_passed = True
    for train_num, expected_idx, desc in test_cases:
        result = await page.evaluate(FIND_TRAIN_ROW, train_num)
        status = "PASS" if result == expected_idx else "FAIL"
        if status == "FAIL":
            all_passed = False
        print(f"  [{status}] FIND_TRAIN_ROW('{train_num}') = {result} (expected {expected_idx}) - {desc}")

    # === Test 3: Class tab scoping ===
    print("\n" + "=" * 60)
    print("CLASS TAB SCOPING TESTS")
    print("=" * 60)

    class_tab_js = """
    () => {
        const rows = document.querySelectorAll('.form-group.no-pad.bull-back.border-all');
        const results = [];
        rows.forEach((row, idx) => {
            const tabs = row.querySelectorAll('.pre-avl');
            const classes = Array.from(tabs).map(
                t => t.querySelector('strong')?.textContent?.trim() || ''
            );
            const heading = row.querySelector('.train-heading strong')?.textContent?.trim() || '';
            results.push({row: idx, train: heading, classes: classes});
        });
        return results;
    }
    """
    class_results = await page.evaluate(class_tab_js)
    for r in class_results:
        print(f"  Row {r['row']}: {r['train']}")
        print(f"    Classes: {r['classes']}")

    # === Test 4: Book Now button scoping ===
    print("\n" + "=" * 60)
    print("BOOK NOW BUTTON TESTS")
    print("=" * 60)

    book_now_js = """
    () => {
        const rows = document.querySelectorAll('.form-group.no-pad.bull-back.border-all');
        const results = [];
        rows.forEach((row, idx) => {
            const bookBtn = row.querySelector('button.btnDefault.train_Search');
            const otherBtn = row.querySelector('button[id^="T_"]');
            results.push({
                row: idx,
                bookNow: bookBtn ? bookBtn.textContent.trim() : 'NOT FOUND',
                bookNowDisabled: bookBtn ? bookBtn.classList.contains('disable-book') : null,
                otherDatesId: otherBtn ? otherBtn.id : 'NOT FOUND',
            });
        });
        return results;
    }
    """
    book_results = await page.evaluate(book_now_js)
    for r in book_results:
        disabled_str = " (DISABLED)" if r.get('bookNowDisabled') else " (ENABLED)"
        print(f"  Row {r['row']}: BookNow={r['bookNow']}{disabled_str}, OtherDates={r['otherDatesId']}")

    print("\n" + "=" * 60)
    if all_passed:
        print("ALL FIND_TRAIN_ROW TESTS PASSED")
    else:
        print("SOME TESTS FAILED - fix FIND_TRAIN_ROW!")
    print("=" * 60)

    await browser.close()
    await pw.stop()


if __name__ == "__main__":
    asyncio.run(run_tests())
