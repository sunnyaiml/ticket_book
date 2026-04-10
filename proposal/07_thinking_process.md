# 07 — Thinking Process: All Ideas Explored

This document captures every idea that came up during the design discussion,
including ideas that were rejected and why. Nothing is omitted.

---

## Question 1: Should We Build a Browser From Scratch?

**Origin**: User asked about pros/cons of building a custom browser engine.

**Initial thinking**:
- Appealing because: maximum control, theoretically lighter than Chromium
- Real Chromium = 25 million lines of C++
- Even V8 (just the JS engine) is ~1.5M lines
- IRCTC uses Angular — requires complete spec-compliant DOM + JS engine
- A hobby browser that passes IRCTC's Angular bootstrap would take 1–2 years minimum
- Zero tatkal tickets would be booked during that time

**Conclusion**: **Eliminated immediately.**

---

## Question 2: Should We Modify Chromium Source?

**Origin**: Exploring the "middle path" between scratch engine and unmodified Chrome.

**Thinking**:
- Chromium is open source — theoretically forkable
- Could disable GPU rendering, remove PDF, remove Bluetooth, remove experimental APIs
- Result: smaller, faster-starting binary
- Problem: achieving what `--disable-gpu --disable-extensions` flags already give you
- Compile time: 6–10 hours per build on a typical Windows machine
- Rebase cost: Chrome releases a new version every 4–6 weeks; re-patching is permanent work
- **The Chrome launch flags in browser_manager.py already achieve 80% of the benefit**

**Conclusion**: **Not worth it. Flags achieve the same result in 15 minutes.**

---

## Question 3: What About PyQt6 + QtWebEngine?

**Origin**: "Embedded Chromium" as an alternative to controlling a separate Chrome process.

**Thinking**:
- QtWebEngine bundles real Chromium inside the Python app
- No separate Chrome process → no profile lock → no "kill Chrome before launch" code
- GUI (PyQt6) and browser (QtWebEngine) are one app
- Sounds clean
- But: entire GUI must be rewritten from CustomTkinter to PyQt6
- Playwright's async CDP automation is far more powerful than QWebEnginePage's `runJavaScript()`
- Profile conflict is already solved in `browser_manager.py` with lightweight profile fallback

**Conclusion**: **Interesting but migration cost > benefit. Stays as a "maybe later" option.**

---

## Question 4: Raw CDP Without Playwright?

**Origin**: "Can we remove Playwright's overhead entirely?"

**Thinking**:
- Playwright IS a CDP wrapper with Python async bindings
- Going raw means: open WebSocket to `ws://localhost:9222/devtools/browser/...`
- Send raw JSON CDP commands manually
- Every convenience method (locator, wait_for_selector, route) must be reimplemented
- Playwright overhead per call: ~2–5ms in Python
- For 50 calls in EX-3 through EX-8: saves ~100-250ms total
- Vs cost: rewrite 2000+ lines of existing stage code

**Partial decision**: Raw CDP is worth it **only for EX-1 Book Now click**.
That's the single most time-sensitive action. Everywhere else, Playwright is fine.

**Conclusion**: **Raw CDP for EX-1 only. Not a full rewrite.**

---

## Question 5: Should We Use an MCP Server?

**Origin**: User observed that how I (AI) edit VS Code through MCP tools is similar
to how a bot could control a browser through browser MCP tools.

**Thinking**:
- Microsoft ships `@playwright/mcp@latest` — gives any LLM Playwright browser control
- The LLM sees the accessibility tree; calls navigate/click/type/screenshot tools
- For IRCTC: "Book train 15018 for me" → LLM calls browser tools step by step
- **The problem**: LLM inference = 500–3000ms per reasoning step
- EX-1 Book Now must fire in < 100ms — LLM is fundamentally incompatible
- But for Prewarm (5–10 min of slack): LLM can be involved fine
- Custom IRCTC MCP Server: expose `start_prewarm()`, `execute_booking_now()` as tools
  - LLM calls `start_prewarm(...)` — deterministic code runs
  - LLM calls `execute_booking_now()` — deterministic code fires EX-1 via CDP
  - LLM never touches the critical path itself

**Conclusion**: **MCP is useful for natural language interface + debugging. Not for execution.**

---

## Question 6: Prebuilt Bot — No LLM, Just Instructions

**Origin**: User said: "Remove the thinking process. Just a bot that follows fixed steps."

**Realization**: **This is already what the orchestrator does.**

The PW1–PW6 + EX1–EX8 pipeline IS a prebuilt bot with a fixed instruction set.
Zero LLM. Zero thinking. Pure sequential Python execution.

The gap is not "add intelligence" — it's "remove runtime overhead during Execute."

**Key insight shift**: The problem is not that the bot needs to "think less." The bot
already doesn't think. The problem is that the bot **discovers** at execute time what
it already knew from prewarm time. That's the waste.

**Conclusion**: **The architecture is right. The remaining problem is runtime discovery overhead.**

---

## Question 7: LLM-Like Page Awareness Without LLM

**Origin**: User said "I want the capability of interaction with web that LLMs have."

**What LLMs get from Playwright MCP:**
- `page.accessibility.snapshot()` → full structured tree of the page
- Can find "the button labeled Book Now" by its meaning, not CSS class
- Takes screenshots and understands them via vision model

**What we can do without LLM:**
- `page.accessibility.snapshot()` → same tree, apply Python rules
- `page.get_by_role("button", name="Book Now")` → semantic, survives CSS changes
- `page.get_by_label("From Station")` → finds input by its label, not selector
- Read `body_text` → detect unexpected states (session expired, new popup, etc.)

**What only LLM can do:**
- Understand a novel unexpected UI (e.g., new IRCTC survey popup never seen before)
- Decide what to do in an ambiguous situation
- Handle completely different page layouts

**Decision**: Build `PageReader` class that wraps `page.accessibility.snapshot()` with
semantic search methods. The bot reads pages like an LLM does — but responds with
Python rules, not inference calls. Zero latency. Full page awareness.

---

## Question 8: How Much Is Actually Saved?

**Origin**: Compare speed of current vs proposed architecture.

**Method**: Code inspection of every EX stage file. Measure every sleep(), every round trip.

**Key discoveries**:
1. `asyncio.sleep(2)` in `ex_continue_submit.py` — unconditional, always runs — **2 seconds wasted**
2. `resolver.resolve()` calls during EX — takes 50–2000ms polling for selectors
3. `count()` + `nth()` re-calls in EX-3 — already known from prewarm, shouldn't be recalculated
4. EX-4 is already optimal — single JS eval, no round trips

**Total recoverable**: 2.5s – 3.6s in the bot-controlled portion of Execute.

---

## The Final Design Decision

```
Keep:    Playwright + Chrome (the engine is right)
Add:     PageReader (accessibility tree semantic search — LLM-like perception, zero latency)
Add:     BookingPlaybook (pre-resolved targets from prewarm — pure replay during execute)
Add:     Raw CDP click for EX-1 (5ms vs 60-450ms)
Fix:     sleep(2) → micro-poll in EX-5 (2000ms → ~200ms)
Harden:  Chrome flags + network block + JS injection (300-1000ms page load improvement)
Future:  Custom IRCTC MCP server for natural language interface
Future:  LLM-powered RecoveryAgent (replaces hard-coded planner.py with actual API call)
```

**No new browser engine. No Chromium fork. No Playwright replacement.**
**Just precision surgery on what is already a good foundation.**
