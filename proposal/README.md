# IRCTC-Fast: Architecture Upgrade Proposal

**Project**: irctc-fast  
**Author**: Sunny  
**Date**: April 2026  
**Status**: Proposal / Pre-Implementation

---

## Documents in This Folder

| File | Description |
|---|---|
| [01_problem_statement.md](./01_problem_statement.md) | What is slow and why in the current implementation |
| [02_proposed_architecture.md](./02_proposed_architecture.md) | Full design: Playbook + Semantic Perception |
| [03_speed_analysis.md](./03_speed_analysis.md) | Stage-by-stage timing: current vs proposed |
| [04_browser_engine_decision.md](./04_browser_engine_decision.md) | Why Playwright+Chrome is the right engine choice |
| [05_mcp_and_bot_design.md](./05_mcp_and_bot_design.md) | MCP server thinking, prebuilt bot design, web perception |
| [06_implementation_roadmap.md](./06_implementation_roadmap.md) | Step-by-step build plan with priorities |
| [07_thinking_process.md](./07_thinking_process.md) | All ideas explored, options rejected, decisions reached |

---

## One-Line Summary

> Replace runtime selector discovery with a **Pre-Recorded Playbook** built during prewarm,
> add a **Semantic Perception Layer** so the bot can read pages like an LLM without inference delay,
> and fire the Book Now click via raw CDP coordinates — saving 2.5–3.6 seconds in the Execute phase.
