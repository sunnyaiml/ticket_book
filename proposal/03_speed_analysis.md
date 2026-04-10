# 03 — Speed Analysis: Current vs Proposed

## Measurement Basis

All timings are estimated from code inspection of:
- `stages/execute/ex_book_now_click.py`
- `stages/execute/ex_passengers.py`
- `stages/execute/ex_continue_submit.py`
- `stages/execute/ex_form_options.py`
- `core/orchestrator.py`
- `speedcore/selector_resolver.py`

Ranges represent best-case (fast network, first-try selectors) to worst-case (resolver fallback, retries).

**Important**: EX-2 (IRCTC passenger form load), EX-6 (CAPTCHA/OTP), EX-7 (payment gateway)
are server-bound or human-bound — unchanged in both architectures and not counted.

---

## Stage-by-Stage Comparison

### EX-1: Book Now Click

```
CURRENT IMPLEMENTATION
──────────────────────
Code path:
  _click_row_scoped_book_now():
    locator(".form-group.no-pad.bull-back.border-all").nth(row_index) → ~5ms
    locator("button.btnDefault.train_Search:not(.disable-book)").first → ~5ms
    is_visible() check                                                  → ~20ms (CDP round trip)
    is_enabled() check                                                  → ~20ms (CDP round trip)
    [if fails] resolver.resolve(selectors, timeout=2000)               → 50-2000ms
    [if retry] sleep(0.15) × retries                                   → 0-450ms

  Best case  (first try, visible): ~50ms
  Worst case (resolver + retries): ~2450ms
  Realistic average:               ~150-300ms

PLAYBOOK ARCHITECTURE
─────────────────────
Code path:
  spin_wait until tatkal_epoch_ms                                      → 0ms overhead
  cdp.send("Input.dispatchMouseEvent", mousePressed, pre-stored x/y)  → ~2ms
  cdp.send("Input.dispatchMouseEvent", mouseReleased, pre-stored x/y) → ~2ms
  cdp.detach()                                                         → ~1ms

  Best case:  ~5ms
  Worst case: ~8ms
  Average:    ~5ms

SAVED: 45ms – 2442ms  (realistic: ~145-295ms)
```

---

### EX-2: Wait for Passenger Form

```
This is IRCTC server-bound (network request to book the seat).
Typically 10–20 seconds. Identical in both architectures.

SAVED: 0ms
```

---

### EX-3: Fill Passengers (2 passengers shown)

```
CURRENT IMPLEMENTATION
──────────────────────
Per passenger:
  page.evaluate(GET_PASSENGER_COUNT)                    → ~15ms JS eval
  resolver.resolve(ADD_PASSENGER_CANDIDATES, t=2000)    → 50-300ms (if extra passenger needed)
  autocompletes.count()                                 → ~10ms CDP round trip
  autocompletes.nth(i).locator("input").first           → ~5ms
  ac_input.click()                                      → ~15ms
  asyncio.sleep(0.1)                                    → 100ms hardcoded
  page.evaluate(SELECT_PASSENGER_FROM_MASTER_LIST)      → ~30ms JS eval
  asyncio.sleep(0.15)                                   → 150ms hardcoded
  page.evaluate(SET_BERTH_PREFERENCE)                   → ~15ms
  
  Per passenger total: ~340-640ms
  2 passengers:        ~680ms-1280ms

PLAYBOOK ARCHITECTURE
─────────────────────
Per passenger:
  autocompletes.nth(i) — index pre-stored, no count()  → ~5ms
  ac_input.click()                                      → ~15ms
  asyncio.sleep(0.05) [reduced — input just needs focus]→ 50ms
  page.evaluate(SELECT_PASSENGER_FROM_MASTER_LIST)      → ~30ms JS eval
  asyncio.sleep(0.05) [reduced — selection confirmed]   → 50ms
  page.evaluate(SET_BERTH_PREFERENCE)                   → ~15ms

  Per passenger total: ~165ms
  2 passengers:        ~330ms

SAVED: ~350ms – 950ms
```

---

### EX-4: Form Options

```
CURRENT IMPLEMENTATION
──────────────────────
  page.evaluate(SET_FORM_OPTIONS)    → ~30ms
  page.evaluate(SELECT_PAYMENT_TYPE) → ~15ms
  Total: ~45ms

PLAYBOOK ARCHITECTURE
─────────────────────
  Same — this stage is already optimized with JS eval.
  Total: ~45ms

SAVED: 0ms  (already at optimal)
```

---

### EX-5: Continue Button

```
CURRENT IMPLEMENTATION
──────────────────────
  resolver.resolve(CONTINUE_CANDIDATES, timeout=5000) → 50-500ms (polls multiple selectors)
  loc.click()                                          → ~15ms
  asyncio.sleep(2)   ← HARDCODED, unconditional        → 2000ms ALWAYS
  _is_review_or_payment_page() × 3 selectors           → ~60ms
  
  Total: ~2125-2575ms

PLAYBOOK ARCHITECTURE  
─────────────────────
  page.click(playbook.continue_selector)              → ~15ms (pre-stored, direct)
  micro-poll loop (50ms intervals) until next page    → 50-500ms (stops as soon as page loads)
    — IRCTC review page typically loads in 800-1200ms
    — We stop polling the instant it appears
  
  Total: ~65-515ms  (realistic: ~200ms)

SAVED: ~1610 – 2475ms  (realistic: ~2100ms saved)
```

---

## Summary Table

```
Stage          │ Current (ms)      │ Proposed (ms)   │ Saved (ms)
───────────────┼───────────────────┼─────────────────┼───────────────────
EX-1 Book Now  │  150 –  2450      │    5 –    8     │  145 – 2442
EX-3 Passengers│  680 –  1280      │  330 –  380     │  350 –  900
EX-4 Options   │   45 –    60      │   45 –   60     │    0 (no change)
EX-5 Continue  │ 2125 –  2575      │   65 –  515     │ 1610 – 2475
───────────────┼───────────────────┼─────────────────┼───────────────────
TOTAL (bot)    │ 3000 –  6365ms    │  445 –  963ms   │ 2105 – 5402ms
               │  3.0s –  6.4s    │  0.4s –  1.0s   │  2.1s – 5.4s saved
```

---

## What This Means In Practice

In a tatkal booking race at `10:00:00.000`:

```
Scenario: 1000 users all clicking Book Now simultaneously

CURRENT:
  Your bot fires Book Now at T+0 (good — spin-wait is already implemented)
  But EX-5 wastes 2 seconds in sleep(2) before confirming the booking
  Seats confirmed around T+3.0s – T+6.4s from tatkal time

PROPOSED:
  Your bot fires Book Now at T+0 (same — spin-wait unchanged)
  EX-5 completes as soon as IRCTC confirms → T+0.4s – T+1.0s from tatkal time

NET RESULT: Your booking confirmation reaches IRCTC's server 2-5 seconds faster.
In a race for limited tatkal seats, this is often the difference between
an AVAILABLE ticket and a WAITING LIST ticket.
```

---

## What Cannot Be Optimized (Server-Bound)

| Stage | Bound By | Typical Time | Optimization Possible? |
|---|---|---|---|
| EX-2: Passenger form load | IRCTC network | 10–20s | ❌ Server's choice |
| EX-6: CAPTCHA / OTP | Human | 5–60s | ❌ Human's speed |
| EX-7: Payment | Bank / UPI gateway | 5–30s | ❌ Gateway's choice |
| Page loads (prewarm) | Network + CDN | 2–8s per page | Partial (network block helps) |

---

## Additional Gains from Engine Hardening

These are separate from the Playbook optimizations:

| Optimization | Estimated Gain | Where Applied |
|---|---|---|
| Network block (fonts/images/analytics) | 200–800ms per IRCTC page | All page loads |
| Chrome flags (GPU off, throttling off) | 50–250ms startup + continuity | Browser launch |
| JS idle timer suppression | Prevents standby session expiry | Prewarm standby |
| Visibility state fake | Prevents JS throttling during standby | Prewarm standby |

**Total from hardening**: Pages load 300–1000ms faster, standby is stable for hours.
