# 06 — Implementation Roadmap

## Priority Order

Ordered by: **Impact × Ease**. Highest impact, lowest effort first.

---

## Phase 1: Quick Wins — Engine Hardening (Est. 2–3 hours)

These changes touch only `browser_manager.py`. Zero risk. Immediate gains on every run.

### Task 1.1: Add Chrome Launch Flags
**File**: `core/browser_manager.py`  
**Where**: `launch_args` list in `launch()` method  
**Add**:
```python
"--disable-gpu",
"--disable-extensions",
"--disable-background-timer-throttling",
"--disable-renderer-backgrounding",
"--disable-hang-monitor",
"--disable-client-side-phishing-detection",
"--disable-ipc-flooding-protection",
"--force-color-profile=srgb",
```
**Gain**: 50–250ms startup improvement, JS stays full-speed when window is backgrounded.

---

### Task 1.2: Network Interception
**File**: `core/browser_manager.py`  
**Where**: New `_setup_page_optimizations(page)` method, called after page is opened  
**Add**: Block images, fonts, analytics, ad networks via `page.route()`  
**Caution**: Keep CAPTCHA images — add exception for `/captcha/` pattern  
**Gain**: 200–800ms per full page load (prewarm pages get faster)

---

### Task 1.3: Extended JS Init Script
**File**: `core/browser_manager.py`  
**Where**: `add_init_script()` call in `launch()`  
**Add**:
- Idle timer suppression (kill `setTimeout` > 3 minutes)
- Fake `document.visibilityState = 'visible'`
- Fake `document.hidden = false`
- Reinforce `navigator.languages`

**Gain**: Session never expires during standby. Chrome doesn't throttle JS during prewarm wait.

---

## Phase 2: Critical Fix — Remove sleep(2) from EX-5 (Est. 1 hour)

This is the single biggest measurable win.

### Task 2.1: Replace Hardcoded Sleep in EX-5
**File**: `stages/execute/ex_continue_submit.py`  
**Change**: Remove `await asyncio.sleep(2)`. Replace with 50ms micro-poll loop that exits
as soon as CAPTCHA input OR payment container is visible.  
**Gain**: ~2000ms saved on every booking (best case closer to 200ms total)

---

## Phase 3: Playbook Architecture (Est. 1–2 days)

Core structural improvement. Builds on Phase 1 and 2 being complete.

### Task 3.1: Create `core/playbook.py`
New file. Define `BookingPlaybook` and `PassengerFieldSet` dataclasses.
No behavior yet — just the data structure.

### Task 3.2: Create `core/page_reader.py`
New file. Wrap `page.accessibility.snapshot()` with:
- `find_button(name_contains)` → returns selector or None
- `find_by_role(role, name)` → generic node finder
- `get_page_type()` → returns LOGIN | TRAIN_RESULTS | PASSENGER_FORM | etc.
- Uses semantic search, not CSS selectors

### Task 3.3: Wire Playbook into PW-4 (TrainSelect)
**File**: `stages/prewarm/pw_train_select.py`  
After `_ensure_book_now_enabled()` succeeds:
- Use PageReader to confirm button by role/name
- Get `bounding_box()` → store (x, y) center in Playbook
- Store `train_row_index` and confirmed selector

### Task 3.4: Wire Playbook into Orchestrator
**File**: `core/orchestrator.py`  
- Create `self.playbook = BookingPlaybook()` in `__init__`
- Pass playbook to EX stages in `execute()`
- PW stages fill the playbook; EX stages read from it

### Task 3.5: Update EX-1 to Use CDP Click via Playbook
**File**: `stages/execute/ex_book_now_click.py`  
- If `playbook.book_now_confirmed == True`: fire `_cdp_click(playbook.book_now_x, playbook.book_now_y)`
- Else: fall back to existing `resolver.resolve()` logic
- This is safe — no regression if playbook wasn't built

### Task 3.6: Update EX-3 to Use Pre-Stored Fields
**File**: `stages/execute/ex_passengers.py`  
- Read passenger row indices from `playbook.passenger_fields`
- Skip `count()` re-check — already known
- Reduce sleep intervals from 0.15s to 0.05s (selection confirmed, no need to wait)

---

## Phase 4: Semantic Locators (Est. 1 day, ongoing)

Make all selectors survive IRCTC UI changes.

### Task 4.1: Convert Book Now to Semantic Locator
```python
# Before (fragile):
"button.btnDefault.train_Search:not(.disable-book)"

# After (semantic — survives class rename):
page.get_by_role("button", name="Book Now")
```

### Task 4.2: Convert Continue Button
```python
# Before:
'button:has-text("Continue")'

# After (more robust):
page.get_by_role("button", name=re.compile(r"Continue|Proceed", re.IGNORECASE))
```

### Task 4.3: Audit all SELECTORS in `config/selectors.py`
For each selector: can it be replaced with `get_by_role()` or `get_by_label()`?
If yes, update. If CSS class is the only option, keep but document as fragile.

---

## Phase 5: MCP Server (Optional, Future)

Only if you want natural language control of the bot.

### Task 5.1: Create `irctc_mcp_server.py`
Expose high-level tools: `start_prewarm()`, `get_page_state()`, `execute_booking_now()`
Use `fastmcp` library (Python). Run as stdio server.

### Task 5.2: Configure in Claude Desktop
Add to `claude_desktop_config.json`. Allows Claude to control your bot via natural language.
The EX-1 click is still deterministic — LLM only calls `execute_booking_now()`, your code fires it.

---

## Testing Plan

### After Each Phase
- Run a test booking in GENERAL quota mode (`tatkal_time: "BOOK_NOW"`) on a real train search
- Monitor phase timings in Dashboard tab
- Compare elapsed_ms from event_bus timing events

### Regression Check
- Phase 1 changes are additive — cannot break existing behavior
- Phase 3 changes are conditional (fallback if playbook not built) — safe

### Timing Measurement
Use existing timing infrastructure in orchestrator:
```python
t0 = time.perf_counter()
# ... stage ...
phase_timings["EX1_book_now"] = (time.perf_counter() - t0) * 1000
```

Target benchmarks after full implementation:
- EX-1: < 20ms
- EX-3: < 500ms (2 passengers)
- EX-5: < 300ms (page transition dependent)
- Total bot-controlled Execute: < 1000ms

---

## Risk Assessment

| Change | Risk Level | Mitigation |
|---|---|---|
| Chrome flags | Low | Flags are additive; Chrome still starts normally |
| Network blocking | Low-Medium | Exception for CAPTCHA URLs; bot still functions if block fails |
| sleep(2) removal | Low | Micro-poll is functionally equivalent; exits same point |
| CDP click for EX-1 | Low | Conditional on playbook.confirmed; falls back if uncertain |
| Playbook wiring | Medium | Guard: if playbook missing, use existing resolver path |
| Semantic locators | Medium | Test each change against live IRCTC; don't replace all at once |
