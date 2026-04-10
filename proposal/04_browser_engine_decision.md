# 04 — Browser Engine Decision

## The Question

Before optimizing, a fundamental question was explored:
> Should we build a custom browser engine, modify an existing one (Chromium),
> or stick with Playwright controlling real Chrome?

This document records that analysis and the final decision.

---

## Option 1: Build Browser Engine From Scratch

**What it means**: Write an HTML parser, CSS layout engine, JavaScript interpreter,
DOM, rendering pipeline, and network stack from scratch in Python or C++.

### Why We Explored It (The Appealing Idea)
- Maximum control over every layer
- Could theoretically strip out everything IRCTC doesn't need
- No dependency on Chrome's update cycle

### Why It's Eliminated

| Reason | Detail |
|---|---|
| **Chromium is 25M lines of code** | Even just understanding the codebase takes months |
| **Build time** | A clean Chromium build takes 8+ hours on a modern PC |
| **JS engine compatibility** | IRCTC uses Angular — requires a complete, spec-compliant V8 engine |
| **Ongoing maintenance** | Every IRCTC frontend change could require engine-level fixes |
| **Security** | Browser engines are extremely high-risk — constant CVE patching |
| **Core goal drift** | Our goal is booking tickets, not browser standards compliance |
| **VERDICT** | **Absolutely not. Not even for personal use.** |

---

## Option 2: Modify Chromium Source Code

**What it means**: Fork the Chromium repository and patch the C++ source to add
custom booking-optimized behavior.

### Why We Explored It
- Real Chromium — full JS/CSS compatibility guaranteed
- Could remove rendering, GPU, and extension overhead
- Custom event loop scheduling for booking bursts

### Why It's Not Worth It For This Project

| Reason | Detail |
|---|---|
| **Compile time** | Still 8+ hours per build cycle |
| **Patch maintenance** | Chrome updates monthly; rebasing patches is continuous work |
| **What you gain** | ~50–200ms from disabling rendering/GPU — same as a Chrome launch flag |
| **Chrome flags already do this** | `--disable-gpu`, `--disable-extensions`, etc. achieve 80% of the same result |
| **VERDICT** | **Over-engineered. Flags achieve the same result in 15 minutes.** |

---

## Option 3: PyQt6 + QtWebEngine (Embedded Chromium)

**What it means**: Use PySide6/PyQt6 with QtWebEngine, which embeds real Chromium inside
your Python app — your GUI and the browser are the same window.

### Why We Explored It
- No separate Chrome process to kill/manage
- No profile conflict issues
- Fully integrated "all-in-one" app

### Why It's Not Worth Migrating To

| Reason | Detail |
|---|---|
| **GUI rewrite** | Entire CustomTkinter GUI must be rewritten in PyQt6 |
| **Playwright advantage** | Playwright's async CDP is better for automation than QWebEnginePage |
| **Profile conflict** | Already solved in `browser_manager.py` with direct/lightweight profile logic |
| **VERDICT** | **Interesting but not worth the migration cost.** |

---

## Option 4: Raw CDP (No Playwright, Direct WebSocket)

**What it means**: Talk to Chrome's DevTools Protocol directly via WebSocket, without
Playwright as a middleware layer.

### Why We Explored It
- Playwright IS a CDP wrapper — going raw saves its overhead
- For the most critical click, every microsecond matters

### Assessment

| Aspect | Detail |
|---|---|
| **Marginal gain** | Saves ~2–5ms of Playwright overhead per call |
| **Implementation cost** | Must rewrite all stage logic from scratch in raw CDP |
| **Middle ground** | Can use raw CDP for ONLY the tatkal click, keeping Playwright everywhere else |
| **VERDICT** | **Only for the Book Now click (EX-1). Not worth full rewrite.** |

---

## Final Decision: Playwright + Chrome (Optimized)

**Keep Playwright + Chrome as the engine. Optimize the control layer.**

This is the correct approach because:

1. **Full IRCTC compatibility** — real Chromium, complete Angular/JS support
2. **Already working** — persistent profile, login, all booking stages
3. **Optimization surface** — Chrome flags, network interception, CDP hybrid for EX-1
4. **Personal use context** — no multi-user scale, no deployment concerns

### What We Add On Top (The "Hardened" Playwright Setup)

```
Chrome Launch Flags:
  --disable-gpu
  --disable-extensions
  --disable-background-timer-throttling    ← keeps JS timers active when window in background
  --disable-renderer-backgrounding         ← full-speed even when alt-tabbed
  --disable-ipc-flooding-protection
  --force-color-profile=srgb

Network Interception (via page.route()):
  Block: *.{png,jpg,gif,webp,svg,woff,woff2,ttf}   ← images and fonts
  Block: google-analytics.com, doubleclick.net, hotjar.com

JS Init Script (via context.add_init_script()):
  - Suppress IRCTC's idle timer (blocks session-expiry popups during standby)
  - Fake document.visibilityState = 'visible' (prevents throttling)
  - Reinforce webdriver = false anti-detection

Raw CDP for EX-1 only:
  Input.dispatchMouseEvent mousePressed + mouseReleased
  Bypasses Playwright routing for the critical Book Now click
```

**Estimated gains from engine hardening alone**: 300–900ms page load reduction,
session stability during standby, 5–20ms EX-1 click improvement.
