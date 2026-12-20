"""Safe Bulk Email Drafter & Structured Data Handler for JARVIS.

Generates personalized email drafts from structured CSV/JSON/inline contact lists
and saves them inside JARVIS AI/workspace for explicit user review before sending.

Safety guarantee: strictly drafts only — NEVER sends emails or spam automatically.
"""

from __future__ import annotations
from paths import WORKSPACE_DIR

import csv
import datetime
import io
import json
from pathlib import Path
from typing import Any

WORKSPACE = WORKSPACE_DIR


def parse_contacts(
    contacts: list[dict[str, Any]] | None = None,
    csv_text: str | None = None,
) -> list[dict[str, str]]:
    parsed: list[dict[str, str]] = []
    if contacts:
        for row in contacts:
            if isinstance(row, dict):
                cleaned = {str(k).strip().lower(): str(v or "").strip() for k, v in row.items()}
                if cleaned.get("email"):
                    parsed.append(cleaned)
    elif csv_text and csv_text.strip():
        reader = csv.DictReader(io.StringIO(csv_text.strip()))
        for row in reader:
            cleaned = {str(k or "").strip().lower(): str(v or "").strip() for k, v in row.items()}
            if cleaned.get("email"):
                parsed.append(cleaned)
    return parsed[:200]


def render_bulk_drafts(
    subject_template: str,
    body_template: str,
    contacts: list[dict[str, str]],
) -> list[dict[str, str]]:
    drafts: list[dict[str, str]] = []
    for c in contacts:
        ctx = {
            "name": c.get("name") or c.get("first_name") or "there",
            "company": c.get("company") or "your team",
            "role": c.get("role") or "the role",
            "email": c["email"],
            **c,
        }
        try:
            subj = subject_template.format(**ctx)
        except KeyError:
            subj = subject_template
        try:
            body = body_template.format(**ctx)
        except KeyError:
            body = body_template
        drafts.append(
            {
                "to": c["email"],
                "name": ctx["name"],
                "company": ctx["company"],
                "subject": subj.strip(),
                "body": body.strip(),
                "status": "draft_pending_review",
            }
        )
    return drafts


def save_draft_batch(drafts: list[dict[str, str]], label: str = "email_batch") -> dict[str, Any]:
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_label = "".join(ch if ch.isalnum() or ch in "_-" else "_" for ch in label)[:40] or "email_batch"
    json_path = WORKSPACE / f"{safe_label}_{stamp}.json"
    md_path = WORKSPACE / f"{safe_label}_{stamp}.md"

    json_path.write_text(json.dumps(drafts, indent=2, ensure_ascii=False), encoding="utf-8")
    md_lines = [f"# Email Draft Batch ({len(drafts)} drafts — Review before sending)\n"]
    for idx, d in enumerate(drafts, start=1):
        md_lines.append(f"## {idx}. To: {d['to']} ({d['name']} · {d['company']})")
        md_lines.append(f"**Subject:** {d['subject']}\n")
        md_lines.append(d["body"])
        md_lines.append("\n---\n")
    md_path.write_text("\n".join(md_lines), encoding="utf-8")

    return {
        "count": len(drafts),
        "json_path": str(json_path),
        "markdown_path": str(md_path),
        "drafts": drafts,
    }


if __name__ == "__main__":
    sample_csv = "name,email,company,role\nAnkush,ankush@example.com,Acme,React Developer\nPriya,priya@example.com,Beta,Frontend Engineer"
    cs = parse_contacts(csv_text=sample_csv)
    assert len(cs) == 2
    ds = render_bulk_drafts(
        "Application for {role} at {company}",
        "Hi {name},\nI am excited to apply for {role} at {company}.",
        cs,
    )
    assert ds[0]["subject"] == "Application for React Developer at Acme"
    assert ds[1]["status"] == "draft_pending_review"
    print("All bulk_email_agent self-tests passed.")
