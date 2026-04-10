# 02 — Proposed Architecture

## Design Goals

1. **Execute phase must be pure replay** — zero discovery, zero polling, zero retry loops
2. **Bot must be page-aware** — can read what's actually on screen (like an LLM), respond with rules (no LLM latency)
3. **Survive IRCTC UI changes** — semantic locators, not fragile CSS classes
4. **No LLM on critical path** — all execution is deterministic Python code
5. **Keep the existing two-stage structure** — Prewarm builds knowledge, Execute uses it

---

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          IRCTC-FAST v4.0                                │
│                                                                         │
│  ┌──────────────────┐        ┌────────────────────────────────────────┐ │
│  │   CustomTkinter  │        │           BookingOrchestrator           │ │
│  │   GUI            │◄──────►│  prewarm() → execute()                  │ │
│  └──────────────────┘        └────────────────┬───────────────────────┘ │
│                                               │                         │
│              ┌────────────────────────────────▼──────────────────────┐  │
│              │                  PREWARM PIPELINE                      │  │
│              │                                                        │  │
│              │  PW1: BrowserManager (Chrome + flags + network block)  │  │
│              │  PW2: Login                                            │  │
│              │  PW3: Journey Form                                     │  │
│              │  PW4: Train Select                                     │  │
│              │  PW5: Time Sync                                        │  │
│              │  PW6: Standby                                          │  │
│              │                         │                             │  │
│              │              ┌──────────▼──────────┐                  │  │
│              │              │  PageReader [NEW]     │ ← reads DOM,    │  │
│              │              │  accessibility tree   │   no LLM        │  │
│              │              └──────────┬──────────┘                  │  │
│              │                         │                             │  │
│              │              ┌──────────▼──────────┐                  │  │
│              │              │  BookingPlaybook[NEW] │ ← stores all    │  │
│              │              │  pre-resolved targets │   confirmed     │  │
│              │              └──────────┬──────────┘   selectors+     │  │
│              └────────────────────────┼──────────────  coordinates   │  │
│                                       │                              │  │
│              ┌────────────────────────▼──────────────────────────────┐  │
│              │                  EXECUTE PIPELINE                      │  │
│              │                                                        │  │
│              │  EX1: CDP coordinate click (from Playbook.book_now_xy) │  │
│              │  EX2: Wait for passenger form                          │  │
│              │  EX3: Fill passengers (Playbook.passenger_fields)     │  │
│              │  EX4: Set form options (JS eval — already fast)        │  │
│              │  EX5: Click Continue (Playbook.continue_selector)     │  │
│              │       + network-event wait (no sleep(2))              │  │
│              │  EX6: CAPTCHA/OTP → human                            │  │
│              │  EX7: Payment                                         │  │
│              │  EX8: PNR extraction                                  │  │
│              └────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Component 1: PageReader (New)

**File**: `core/page_reader.py`

**Purpose**: Give the bot LLM-like page awareness without any LLM inference.
Reads the Playwright accessibility snapshot and provides semantic search.

```python
class PageReader:
    def __init__(self, page):
        self.page = page

    async def snapshot(self) -> dict:
        """Get full accessibility tree of current page."""
        return await self.page.accessibility.snapshot()

    async def find_button(self, name_contains: str, enabled_only: bool = True) -> str | None:
        """Find a button by its label text. Returns CSS selector or None."""
        snap = await self.snapshot()
        node = self._search(snap, role="button", name_contains=name_contains)
        if node and (not enabled_only or not node.get("disabled")):
            return f'[role="button"][aria-label*="{node["name"]}"]'
        return None

    async def find_input(self, label_contains: str) -> str | None:
        """Find an input field by its associated label text."""
        ...

    async def get_page_type(self) -> str:
        """Return: LOGIN | TRAIN_RESULTS | PASSENGER_FORM | REVIEW | PAYMENT | CONFIRMATION | UNKNOWN"""
        ...

    async def is_element_present(self, role: str, name: str) -> bool:
        """Check if an element with given role+name is present on page."""
        ...

    def _search(self, node: dict, role: str, name_contains: str) -> dict | None:
        """Recursively search accessibility tree for matching node."""
        if node.get("role") == role:
            node_name = (node.get("name") or "").lower()
            if name_contains.lower() in node_name:
                return node
        for child in node.get("children", []):
            result = self._search(child, role, name_contains)
            if result:
                return result
        return None
```

### Why This Matters
- `page.accessibility.snapshot()` gives the same structural view that Playwright MCP sends to LLMs
- But instead of sending it to Claude and waiting 1000ms for a response, we apply Python rules instantly
- Survives IRCTC CSS class changes — reads by semantic meaning (role + name), not `.btnDefault.train_Search`

---

## Component 2: BookingPlaybook (New)

**File**: `core/playbook.py`

**Purpose**: Store all pre-resolved targets from prewarm so Execute performs zero discovery.

```python
from dataclasses import dataclass, field

@dataclass
class PassengerFieldSet:
    row_index: int
    autocomplete_selector: str    # p-autocomplete selector for this passenger row
    confirmed_visible: bool = False

@dataclass
class BookingPlaybook:
    # ── EX-1: Book Now ──────────────────────────────────────────────────
    book_now_selector: str = ""     # Best selector, pre-validated
    book_now_x: float = 0.0         # Screen X coordinate (for CDP click)
    book_now_y: float = 0.0         # Screen Y coordinate (for CDP click)
    book_now_confirmed: bool = False # Was the button visible + enabled in prewarm?
    train_row_index: int = 0

    # ── EX-3: Passengers ────────────────────────────────────────────────
    passenger_count: int = 0
    passenger_fields: list[PassengerFieldSet] = field(default_factory=list)

    # ── EX-5: Continue ──────────────────────────────────────────────────
    continue_selector: str = ""     # Pre-validated Continue button selector

    # ── Timing ──────────────────────────────────────────────────────────
    tatkal_epoch_ms: int = 0        # Pre-computed: absolute ms timestamp to fire EX-1
    playbook_built_at: float = 0.0  # When playbook was constructed (for debug)
```

### How Prewarm Builds the Playbook

```
PW4 (TrainSelect) finishes
    ↓
PageReader reads accessibility tree → confirms "Book Now" button exists and is enabled
    ↓
Playwright gets bounding_box() of Book Now button → stores (x, y) center point
    ↓
Playbook.book_now_x = center_x
Playbook.book_now_y = center_y
Playbook.book_now_selector = confirmed selector
Playbook.book_now_confirmed = True
    ↓
Standby begins — Playbook is frozen and ready
```

---

## Component 3: Engine Hardening (Upgrades to BrowserManager)

**File**: `core/browser_manager.py` (modified)

### 3a. Additional Chrome Launch Flags

```python
extra_flags = [
    "--disable-gpu",
    "--disable-extensions",
    "--disable-background-timer-throttling",   # ← critical: JS timers stay fast in background
    "--disable-renderer-backgrounding",         # ← critical: page runs full-speed even alt-tabbed
    "--disable-hang-monitor",
    "--disable-client-side-phishing-detection",
    "--disable-ipc-flooding-protection",
    "--force-color-profile=srgb",
    "--aggressive-cache-discard",
]
```

### 3b. Network Interception

```python
async def _setup_network_blocks(self, page):
    BLOCK_PATTERNS = [
        "**/*.{png,jpg,jpeg,gif,webp,svg,ico}",
        "**/*.{woff,woff2,ttf,eot,otf}",
        "**/google-analytics.com/**",
        "**/googletagmanager.com/**",
        "**/doubleclick.net/**",
        "**/hotjar.com/**",
        "**/facebook.net/**",
    ]
    for pattern in BLOCK_PATTERNS:
        await page.route(pattern, lambda route: route.abort())
```

### 3c. JS Init Script (Extended)

```python
INIT_SCRIPT = """
    // Anti-detection
    Object.defineProperty(navigator, 'webdriver', { get: () => false });
    Object.defineProperty(navigator, 'languages', { get: () => ['en-IN', 'en'] });

    // Suppress IRCTC idle timer (prevents "session expired" popup during standby)
    const _origSetTimeout = window.setTimeout;
    window.setTimeout = function(fn, delay, ...args) {
        if (delay > 180000) return 0;  // kill anything > 3 min (idle detection)
        return _origSetTimeout(fn, delay, ...args);
    };

    // Keep page "visible" even when minimized (prevents Chrome throttling)
    Object.defineProperty(document, 'hidden', { get: () => false });
    Object.defineProperty(document, 'visibilityState', { get: () => 'visible' });
"""
```

---

## Component 4: EX-5 Sleep Removal

**File**: `stages/execute/ex_continue_submit.py` (modified)

Replace:
```python
await loc.click()
await asyncio.sleep(2)   # ← unconditional 2 second waste
if not await self._is_review_or_payment_page():
    ...
```

With:
```python
await loc.click()
# Wait for actual network response or DOM change — no arbitrary sleep
async def page_transition_done():
    NEXT_PAGE_SELECTORS = [
        SELECTORS["CAPTCHA"]["INPUT"],
        SELECTORS["PAYMENT"]["PAY_TYPE_CONTAINER"],
    ]
    for sel in NEXT_PAGE_SELECTORS:
        try:
            if await self.page.locator(sel).first.is_visible():
                return True
        except Exception:
            pass
    return False

deadline = asyncio.get_event_loop().time() + 15
while asyncio.get_event_loop().time() < deadline:
    if await page_transition_done():
        break
    await asyncio.sleep(0.05)   # 50ms micro-poll (vs hardcoded 2000ms)
```

---

## Component 5: EX-1 Raw CDP Click

**File**: `stages/execute/ex_book_now_click.py` (modified)

```python
async def _cdp_click(self, x: float, y: float):
    """Fire raw CDP mouse click — bypasses all Playwright event routing."""
    cdp = await self.page.context.new_cdp_session(self.page)
    try:
        await cdp.send("Input.dispatchMouseEvent", {
            "type": "mousePressed", "x": x, "y": y,
            "button": "left", "clickCount": 1, "modifiers": 0
        })
        await cdp.send("Input.dispatchMouseEvent", {
            "type": "mouseReleased", "x": x, "y": y,
            "button": "left", "clickCount": 1, "modifiers": 0
        })
    finally:
        await cdp.detach()
```

Used during Execute only when `playbook.book_now_confirmed = True`.
Falls back to current `resolver.resolve()` if playbook wasn't built.

---

## Data Flow Summary

```
PREWARM
  PW1 → BrowserManager.launch() [hardened flags + network block + JS injection]
  PW2 → Login
  PW3 → JourneyForm
  PW4 → TrainSelect → PageReader.confirm_book_now() → BoundingBox → Playbook.set_book_now(x, y)
  PW5 → TimeSync → Playbook.set_tatkal_epoch(ms)
  PW6 → Standby

EXECUTE (pure replay from Playbook — zero discovery)
  EX1 → spin_wait(playbook.tatkal_epoch_ms) → _cdp_click(playbook.book_now_x, playbook.book_now_y)
  EX2 → wait_for_passenger_form() [IRCTC server-bound, unchanged]
  EX3 → fill_passenger(playbook.passenger_fields[0])
        fill_passenger(playbook.passenger_fields[1])
  EX4 → page.evaluate(SET_FORM_OPTIONS) [unchanged, already fast]
  EX5 → page.click(playbook.continue_selector) → micro-poll for next page (no sleep(2))
  EX6 → CAPTCHA/OTP → human
  EX7 → Payment
  EX8 → PNR extraction
```
