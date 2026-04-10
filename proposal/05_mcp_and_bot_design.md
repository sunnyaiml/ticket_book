# 05 — MCP Server Thinking & Prebuilt Bot Design

## How This Idea Was Explored

This document captures the full thinking process about MCP servers, browser control
patterns, and what the right design philosophy is for this project.

---

## What Is MCP (Model Context Protocol)?

MCP is Anthropic's protocol for giving AI/LLMs access to external tools.
The same way I (the AI) can edit files in VS Code using `read_file`, `write_file`, `run_command`
tools — an LLM can control a browser using `screenshot`, `navigate`, `click`, `type` tools.

```
Normal LLM interaction:
  User → "Book train 15018 for me"
  LLM  → calls browser_screenshot() → sees page
  LLM  → calls browser_click(selector="btn-login") → page changes  
  LLM  → calls browser_type(selector="input", text="username") → typed
  [continues until booking is done]
```

Microsoft ships `@playwright/mcp` — a ready-made MCP server that gives any LLM full
Playwright browser control using the accessibility tree (not just pixel screenshots).

---

## The Key Question for IRCTC-Fast

> "Can we have the web interaction capability that LLMs have, without the LLM thinking overhead?"

**Answer**: Yes. The capability that makes LLMs useful for browser tasks is:

1. **Read what's on the page** — via accessibility tree / screenshot
2. **Understand the structure** — find buttons, inputs, links by meaning
3. **Decide what to do** — this is where LLM reasoning adds value
4. **Execute the action** — click, type, navigate

The LLM is only needed for step 3. Steps 1, 2, and 4 can be done by Playwright directly
with zero inference delay.

**Replace step 3 (LLM reasoning) with pre-written Python rules.**

---

## The Prebuilt Bot Model

What the user described: "A prebuilt bot with a set of instructions — login, type train details,
search, select. No thinking process. Just execute steps."

This is called **deterministic scripted automation**. It already exists in irctc-fast:

```
Step 1: Launch browser → login (PW1, PW2)
Step 2: Fill journey form → click search (PW3)
Step 3: Find train → click class → select date (PW4)
Step 4: Sync time → standby (PW5, PW6)
Step 5: Book Now click at T+0 (EX1)
Step 6: Fill passengers (EX3)
Step 7: Continue → CAPTCHA → Payment → PNR (EX5-EX8)
```

Zero LLM in this entire chain. Pure sequential instruction execution.

---

## Why MCP Without LLM Makes No Sense (And What Does)

If we remove the LLM from MCP, we just have "a script calling browser tools in order" —
which is exactly what Playwright stages already do. So MCP-without-LLM is just
"a more structured version of what we have."

**Where MCP adds real value in this project:**

### 1. Natural Language Interface (Optional, Future)

```
# Current way to trigger booking:
  Open GUI → fill journey form fields → click START PREWARM

# With IRCTC MCP Server:
  "Book train 15018 for me and pushpa from MAU to KYN on 9 June in 3A class tatkal"
  → LLM parses this → calls irctc_mcp.start_prewarm(...) → bot runs
```

The LLM does ONLY the parsing (fast, one-shot), then the bot handles everything.
The EX-1 click still fires from deterministic code.

### 2. Microsoft Playwright MCP — For Debugging (Use Now, Already Exists)

Add to Claude Desktop config:
```json
{
  "mcpServers": {
    "playwright": {
      "command": "npx",
      "args": ["@playwright/mcp@latest", "--browser", "chrome",
               "--user-data-dir", "C:\\Users\\sunny\\AppData\\Local\\Google\\Chrome\\User Data"]
    }
  }
}
```

Then tell Claude: "Go to irctc.co.in and tell me what the Book Now button's exact
CSS selector is" — Claude navigates with your Chrome profile and reports back.
Useful for maintaining selectors when IRCTC changes their UI.

### 3. Custom IRCTC MCP Server (Future Enhancement)

```python
# irctc_mcp_server.py
from mcp.server.fastmcp import FastMCP
mcp = FastMCP("irctc-fast")

@mcp.tool()
async def start_prewarm(from_station, to_station, date, train_number, travel_class):
    """Launch the full prewarm pipeline."""
    ...

@mcp.tool()
async def get_page_state() -> dict:
    """What's currently on screen — page type, challenge detected, URL."""
    ...

@mcp.tool()
async def execute_booking_now() -> dict:
    """Fire the speed-critical Execute pipeline."""
    ...
```

---

## The Semantic Web Perception Layer

The other capability LLMs have: **reading page structure semantically**.

Instead of:
```python
# fragile: breaks when IRCTC renames CSS class
await page.click("button.btnDefault.train_Search:not(.disable-book)")
```

Use:
```python
# robust: finds button by what it IS, not CSS class
await page.get_by_role("button", name="Book Now").first.click()
```

Or use the accessibility tree directly:
```python
snapshot = await page.accessibility.snapshot()
# → {"role": "list", "children": [
#     {"role": "button", "name": "Book Now", "disabled": False, ...}
#   ]}
# → find by role + name → always works regardless of CSS class changes
```

This is how Playwright MCP gives LLMs page awareness. We use the same tree,
but apply Python rules instead of LLM inference.

**Gain**: Bot survives IRCTC UI updates. No manual selector maintenance.

---

## The Rule: LLM Timing on Critical Path

```
PREWARM      → LLM CAN be involved (minutes of slack time)
STANDBY      → LLM monitoring is fine
EX-1 CLICK   → LLM MUST NOT be involved (< 1 second budget)
EX-2 to EX-5 → LLM marginal (but adds 500-2000ms risk)
EX-6 CAPTCHA → Human anyway
EX-7 PAYMENT → Human involved anyway
```

LLM API latency: Claude/GPT-4o = 500ms–3000ms per call.
At tatkal time: **every 500ms = potential difference between ticket and waitlist.**

**Golden rule: Nothing that requires network inference sits between tatkal trigger and booking confirm.**
