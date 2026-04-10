from __future__ import annotations

import asyncio
import json
import os
from dataclasses import asdict, is_dataclass
from datetime import datetime

from speedcore.js_injector import DISMISS_POPUPS
from utils.logger import log_error

from agent.native_windows import (
    compute_screen_point,
    ensure_foreground,
    get_foreground_window_bounds,
    native_click,
    point_in_bounds,
)
from agent.perception import capture_snapshot
from agent.planner import build_decision
from agent.types import AgentDecision, GoalType


class RecoveryAgent:
    def __init__(self, config, event_bus):
        self.config = config
        self.event_bus = event_bus
        self.agent_config = config.get("AGENT", {})
        self.enabled = self.agent_config.get("enabled", True)
        self.trace_path = self._create_trace_path()

    def _create_trace_path(self):
        logs_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
        os.makedirs(logs_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
        return os.path.join(logs_dir, f"agent-trace-{stamp}.jsonl")

    def _trace(self, event_type: str, payload: dict):
        row = {
            "timestamp": datetime.now().isoformat(),
            "event": event_type,
            **payload,
        }
        try:
            with open(self.trace_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError:
            pass

    def _emit(self, event_type: str, **payload):
        self.event_bus.emit(event_type, **payload)
        self._trace(event_type, payload)

    async def attempt_recovery(self, page, goal: GoalType, phase: str, validators, failure_reason: str = "") -> bool:
        if not self.enabled or self.agent_config.get("mode") != "fallback_only":
            return False

        max_attempts = int(self.agent_config.get("max_recovery_attempts", 2))
        threshold = float(self.agent_config.get("auto_execute_confidence", 0.74))
        action_timeout = max(500, int(self.agent_config.get("takeover_timeout_ms", 3000))) / 1000.0

        for attempt in range(1, max_attempts + 1):
            self._emit(
                "agent_takeover",
                phase=phase,
                goal=goal.value,
                attempt=attempt,
                reason=failure_reason or "stage failure boundary",
            )
            self._emit("agent_status", status="takeover", phase=phase, goal=goal.value)

            snapshot = await capture_snapshot(page, phase, goal, self.config)
            self._trace("agent_snapshot", {
                "phase": phase,
                "goal": goal.value,
                "page_label": snapshot.page_label.value,
                "url": snapshot.url,
                "title": snapshot.title,
                "challenge_detected": snapshot.challenge_detected,
                "screenshot_path": snapshot.screenshot_path,
                "window_bounds": snapshot.window_bounds,
            })

            if snapshot.challenge_detected and self.agent_config.get("safe_pause_on_challenge", True):
                self._emit("agent_status", status="challenge_pause", phase=phase, goal=goal.value)

            decision = build_decision(snapshot)
            self._emit(
                "agent_decision",
                phase=phase,
                goal=goal.value,
                reason=decision.reason,
                confidence=decision.confidence,
                expected_label=decision.expected_label.value,
                resume_condition=decision.resume_condition,
            )

            if decision.confidence < threshold:
                self._emit("agent_status", status="low_confidence", phase=phase, goal=goal.value)
                continue

            if await self._run_validators(validators):
                self._emit("agent_resume", phase=phase, goal=goal.value, status="already_recovered")
                return True

            for action in decision.actions:
                try:
                    ran = await asyncio.wait_for(
                        self._execute_action(page, action, snapshot, phase, goal, decision),
                        timeout=action_timeout,
                    )
                except asyncio.TimeoutError:
                    self._trace("agent_action_error", {
                        "phase": phase,
                        "goal": goal.value,
                        "action": action.kind,
                        "target": action.target or action.value or "",
                        "error": "action timeout",
                    })
                    ran = False
                if ran and await self._run_validators(validators):
                    self._emit("agent_resume", phase=phase, goal=goal.value, status="recovered")
                    self._emit("agent_status", status="idle", phase=phase, goal=goal.value)
                    return True

            self._emit("agent_status", status="retrying", phase=phase, goal=goal.value)

        self._emit("agent_status", status="failed", phase=phase, goal=goal.value)
        return False

    async def _run_validators(self, validators):
        for validator in validators:
            try:
                if await validator():
                    return True
            except Exception:
                continue
        return False

    async def _execute_action(self, page, action, snapshot, phase: str, goal: GoalType, decision: AgentDecision):
        self._emit(
            "agent_action",
            phase=phase,
            goal=goal.value,
            action=action.kind,
            target=action.target or action.value or "",
            description=action.description,
        )
        try:
            if action.kind == "dismiss_popups":
                await page.evaluate(DISMISS_POPUPS)
                return True
            if action.kind == "click_selector":
                loc = page.locator(action.target).first
                if await loc.is_visible():
                    await loc.click()
                    await asyncio.sleep(0.15)
                    return True
                return False
            if action.kind == "focus_selector":
                loc = page.locator(action.target).first
                if await loc.is_visible():
                    await loc.click()
                    return True
                return False
            if action.kind == "click_text":
                loc = page.get_by_text(action.value, exact=False).first
                if await loc.is_visible():
                    await loc.click()
                    await asyncio.sleep(0.15)
                    return True
                return False
            if action.kind == "press_key":
                await page.keyboard.press(self._vk_to_playwright_key(action.value))
                await asyncio.sleep(0.1)
                return True
            if action.kind == "native_click_selector":
                if not self.agent_config.get("allow_native_input", True):
                    return False
                return await self._native_click_selector(page, action.target, snapshot)
            if action.kind == "native_click_text":
                if not self.agent_config.get("allow_native_input", True):
                    return False
                loc = page.get_by_text(action.value, exact=False).first
                return await self._native_click_locator(page, loc, snapshot)
        except Exception as exc:
            log_error(f"Agent action failed: {action.kind}", exc)
            self._trace("agent_action_error", {
                "phase": phase,
                "goal": goal.value,
                "action": action.kind,
                "target": action.target or action.value or "",
                "error": str(exc),
            })
        return False

    def _vk_to_playwright_key(self, vk_code: str):
        mapping = {
            "27": "Escape",
            "116": "F5",
        }
        return mapping.get(str(vk_code), str(vk_code))

    async def _native_click_selector(self, page, selector: str, snapshot):
        loc = page.locator(selector).first
        return await self._native_click_locator(page, loc, snapshot)

    async def _native_click_locator(self, page, locator, snapshot):
        try:
            if not await locator.is_visible():
                return False
        except Exception:
            return False

        box = await locator.bounding_box()
        if not box or not snapshot.metrics:
            return False

        window = ensure_foreground("chrome") or get_foreground_window_bounds()
        if not window:
            return False

        if "chrome" not in window.title.lower() and "irctc" not in window.title.lower():
            self._trace("agent_guardrail", {"reason": "foreground_window_mismatch", "title": window.title})
            return False

        x, y = compute_screen_point(box, snapshot.metrics, window)
        if not point_in_bounds(x, y, window):
            bounds_payload = asdict(window) if is_dataclass(window) else {
                "left": getattr(window, "left", None),
                "top": getattr(window, "top", None),
                "right": getattr(window, "right", None),
                "bottom": getattr(window, "bottom", None),
                "title": getattr(window, "title", ""),
                "hwnd": getattr(window, "hwnd", None),
            }
            self._trace("agent_guardrail", {
                "reason": "point_outside_window",
                "point": {"x": x, "y": y},
                "bounds": bounds_payload,
            })
            return False

        native_click(x, y)
        await asyncio.sleep(0.2)
        return True
