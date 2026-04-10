# 01 — Problem Statement

## What irctc-fast Does Today

irctc-fast is a personal Python automation tool for booking IRCTC train tickets faster than
doing it manually. It runs on a local Windows machine. It uses Playwright to control a real
Chrome browser, and executes a two-stage orchestration:

- **Prewarm** (5–10 min before tatkal): Launch browser → Login → Fill journey form →
  Search trains → Select train → Sync time → Enter standby
- **Execute** (at tatkal time): Click Book Now at exact millisecond → Fill passengers →
  Set options → Continue → CAPTCHA/OTP → Payment → Extract PNR

The architecture is fundamentally correct. The problem is **how the Execute phase works internally**.

---

## The Core Problem: Runtime Discovery During Speed-Critical Execution

Every step in Execute currently performs **live exploration of the DOM** to find what to act on:

```
EX-1 (Book Now click):
  → _click_row_scoped_book_now()
      → locator(".form-group.no-pad.bull-back.border-all").nth(row_index)
      → locator("button.btnDefault.train_Search:not(.disable-book)").first
      → is_visible() check   ← round trip to browser engine
      → is_enabled() check   ← round trip to browser engine
      → if fails: resolver.resolve(selectors, timeout=2000)  ← polls up to 2 seconds
      → retry loop × 3 with sleep(0.15) between each        ← 300–450ms wasted
```

At `10:00:00.000` when tatkal opens, every millisecond is shared with every other user
booking the same train. Runtime discovery adds **60–450ms** to this most critical click.

---

## Problem Breakdown by Stage

### EX-1: Book Now Click (most critical)

**Root cause**: The bot doesn't know for certain where the Book Now button is until it
checks again at execution time. It saw it during prewarm (PW-4), but doesn't store the
pre-verified coordinates for direct reuse.

**Symptoms**:
- 3 is_visible/is_enabled round trips × ~20ms each
- Resolver polling fallback up to 2000ms
- Retry loop with 150ms sleep gaps
- **Total overhead: 60–450ms on the critical path**

---

### EX-3: Fill Passengers (2 passengers)

**Root cause**: For each passenger, the bot re-discovers:
- How many autocomplete inputs exist (`locator.count()`)
- Which one is nth (`nth(i)`)
- Where the sub-input is (`locator("input").first`)

**Symptoms**:
- Per-passenger: `count()` eval + `nth()` + `locator("input")` + click + `sleep(0.1)` + JS eval
- 2 passengers × overhead = 400–800ms extra
- `sleep(0.1)` + `sleep(0.15)` hardcoded between steps

---

### EX-5: Continue Button (worst offender after EX-1 timing)

**Root cause**: Two separate problems:
1. `resolver.resolve(CONTINUE_CANDIDATES, timeout=5000)` — tries multiple selectors live
2. **`await asyncio.sleep(2)` hardcoded** after clicking Continue — unconditional 2-second wait
   regardless of whether the next page has loaded or not

**Symptoms**:
- The `sleep(2)` alone costs 2 seconds on every booking — completely unnecessary if the
  next page loads in 800ms (which it often does)

---

### EX-4: Form Options

**Current state**: Already optimized — single `page.evaluate(SET_FORM_OPTIONS)` call.
No problem here.

---

## Secondary Problem: Fragile CSS Selectors

The bot uses CSS class-based selectors like:
```
.form-group.no-pad.bull-back.border-all
button.btnDefault.train_Search:not(.disable-book)
```

IRCTC uses Angular and regularly updates their frontend. When a CSS class name changes,
the bot breaks completely until the selector is manually updated in `config/selectors.py`.

The bot has **no ability to adapt** — it only knows to look for the exact string it was
programmed with.

---

## Summary of Problems

| Problem | Impact | Stage |
|---|---|---|
| Runtime selector discovery on Book Now | **60–450ms** on tatkal critical path | EX-1 |
| No pre-stored coordinates for direct CDP click | Missed tatkal opportunity | EX-1 |
| Per-passenger `count()` + `nth()` re-discovery | **400–800ms** extra | EX-3 |
| Hardcoded `sleep(2)` in Continue | **2000ms** unconditional waste | EX-5 |
| Fragile CSS class selectors | Bot breaks on IRCTC UI updates | All |
| No page-reading capability | Bot can't detect unexpected UI states | All |

**Total recoverable time: ~2.5s – 3.6s in the bot-controlled portion of Execute.**
