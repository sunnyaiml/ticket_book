from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SemanticNode:
    role: str
    name: str
    disabled: bool = False


class PageReader:
    """
    Semantic page reader using Playwright accessibility snapshot data.
    Keeps logic deterministic and local (no LLM on critical path).
    """

    def __init__(self, page):
        self.page = page

    async def snapshot(self) -> dict:
        if not getattr(self.page, "accessibility", None):
            return {}
        snap = await self.page.accessibility.snapshot()
        return snap or {}

    async def find_by_role_name(self, role: str, name_contains: str, enabled_only: bool = True) -> SemanticNode | None:
        snap = await self.snapshot()
        if not snap:
            return None
        node = self._search(snap, role=role, name_contains=name_contains)
        if not node:
            return None
        if enabled_only and node.get("disabled"):
            return None
        return SemanticNode(
            role=str(node.get("role") or ""),
            name=str(node.get("name") or ""),
            disabled=bool(node.get("disabled")),
        )

    async def find_button(self, name_contains: str, enabled_only: bool = True) -> str | None:
        node = await self.find_by_role_name("button", name_contains, enabled_only=enabled_only)
        if not node or not node.name:
            return None
        # Selector string for traceability/fallback; actions should still use get_by_role when possible.
        safe_name = node.name.replace('"', '\\"')
        return f'[role="button"][aria-label*="{safe_name}"]'

    async def get_page_type(self) -> str:
        snap = await self.snapshot()
        text = self._flatten_text(snap).lower()

        if "login" in text and ("password" in text or "username" in text):
            return "LOGIN"
        if "book now" in text or "available" in text:
            return "TRAIN_RESULTS"
        if "passenger" in text and "age" in text:
            return "PASSENGER_FORM"
        if "captcha" in text or "review your journey" in text:
            return "REVIEW"
        if "payment" in text or "upi" in text or "pay" in text:
            return "PAYMENT"
        if "pnr" in text or "booking confirmed" in text:
            return "CONFIRMATION"
        return "UNKNOWN"

    def _search(self, node: dict, role: str, name_contains: str) -> dict | None:
        node_role = str(node.get("role") or "").lower()
        node_name = str(node.get("name") or "")
        if node_role == role.lower() and name_contains.lower() in node_name.lower():
            return node

        for child in node.get("children", []) or []:
            found = self._search(child, role, name_contains)
            if found:
                return found
        return None

    def _flatten_text(self, node: dict) -> str:
        if not node:
            return ""
        parts = [str(node.get("name") or ""), str(node.get("value") or "")]
        for child in node.get("children", []) or []:
            parts.append(self._flatten_text(child))
        return " ".join(filter(None, parts))
