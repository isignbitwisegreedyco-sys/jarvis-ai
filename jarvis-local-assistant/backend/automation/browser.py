"""Controlled browser automation helper with form-field extraction and approval-gated Playwright execution."""

from __future__ import annotations

from html.parser import HTMLParser
from typing import Any
from urllib.parse import urlparse

from backend.security.approvals import ApprovalQueue
from backend.security.permissions import PermissionManager


class _FormFieldParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.fields: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"input", "textarea", "select"}:
            attr_map = {k: (v or "") for k, v in attrs}
            self.fields.append(
                {
                    "tag": tag,
                    "type": attr_map.get("type", "text" if tag == "input" else tag),
                    "name": attr_map.get("name", ""),
                    "id": attr_map.get("id", ""),
                    "placeholder": attr_map.get("placeholder", ""),
                }
            )


def _is_https_url(url: str) -> bool:
    parsed = urlparse((url or "").strip())
    return parsed.scheme == "https" and bool(parsed.hostname) and parsed.hostname.lower() not in {"localhost", "127.0.0.1"}


class BrowserController:
    """Scans HTML forms and executes Playwright fills/submissions strictly behind user approvals."""

    def __init__(self, approvals: ApprovalQueue | None = None, permissions: PermissionManager | None = None) -> None:
        self.approvals = approvals or ApprovalQueue()
        self.permissions = permissions or PermissionManager()

    def extract_fields(self, html: str) -> list[dict[str, str]]:
        parser = _FormFieldParser()
        parser.feed(html or "")
        return parser.fields

    def plan_form_submission(self, url: str, values: dict[str, str]) -> dict[str, Any]:
        req = self.approvals.request(
            action="submit_form",
            description=f"Submit form to {url} with {len(values)} field(s).",
            payload={"url": url, "values": dict(values)},
        )
        self.permissions.log_event("submit_form", "awaiting_approval", {"url": url, "approval_id": req["id"]})
        return {
            "ok": True,
            "requires_approval": True,
            "status": "awaiting_user_approval",
            "approval": req,
        }

    async def execute_approved_submission(
        self,
        approval_id: str,
        *,
        submit: bool = False,
        headless: bool = True,
        timeout_ms: int = 20000,
    ) -> dict[str, Any]:
        """Execute a Playwright form fill (and optional submit) ONLY for an approved request."""
        item = self.approvals._items.get(approval_id)  # noqa: SLF001
        if not item:
            return {"ok": False, "error": "Approval request not found."}
        if item.status != "approved":
            self.permissions.log_event("submit_form", "blocked_unapproved", {"approval_id": approval_id, "status": item.status})
            return {"ok": False, "error": f"Execution blocked: approval status is '{item.status}', not 'approved'."}

        url = str(item.payload.get("url") or "").strip()
        values = item.payload.get("values") or {}
        if not _is_https_url(url):
            self.permissions.log_event("submit_form", "blocked_url", {"approval_id": approval_id, "url": url})
            return {"ok": False, "error": "Only public HTTPS URLs are permitted for browser execution."}

        try:
            from playwright.async_api import async_playwright
        except Exception as exc:
            return {"ok": False, "error": f"Playwright unavailable: {exc}"}

        filled: list[str] = []
        missing: list[str] = []
        submitted = False
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=headless)
                try:
                    page = await browser.new_page()
                    await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                    for field_key, value in values.items():
                        selector = f'[name="{field_key}"], #{field_key}'
                        locator = page.locator(selector).first
                        if await locator.count() > 0:
                            tag = (await locator.evaluate("el => el.tagName.toLowerCase()")) or ""
                            if tag == "select":
                                await locator.select_option(str(value))
                            else:
                                await locator.fill(str(value))
                            filled.append(field_key)
                        else:
                            missing.append(field_key)

                    if submit:
                        btn = page.locator('button[type="submit"], input[type="submit"]').first
                        if await btn.count() > 0:
                            await btn.click()
                            await page.wait_for_load_state("domcontentloaded", timeout=timeout_ms)
                            submitted = True
                finally:
                    await browser.close()
        except Exception as exc:
            self.permissions.log_event("submit_form", "execution_error", {"approval_id": approval_id, "error": str(exc)})
            return {"ok": False, "error": f"Playwright execution failed: {exc}", "filled": filled, "missing": missing}

        item.status = "executed"
        self.permissions.log_event(
            "submit_form",
            "executed",
            {"approval_id": approval_id, "url": url, "filled": filled, "missing": missing, "submitted": submitted},
        )
        return {
            "ok": True,
            "approval_id": approval_id,
            "url": url,
            "filled": filled,
            "missing": missing,
            "submitted": submitted,
        }
