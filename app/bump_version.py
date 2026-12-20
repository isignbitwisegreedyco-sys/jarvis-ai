"""Append-only version bumper for JARVIS AI.

Updates VERSION.json and prepends a matching section to CHANGELOG.md while
preserving every historical release entry.

Usage:
    python app/bump_version.py 2.7.1 "Short Release Title" "Change 1" "Change 2"
"""
from __future__ import annotations

import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = ROOT / "VERSION.json"
CHANGELOG_FILE = ROOT / "CHANGELOG.md"


def bump_version(version: str, title: str, changes: list[str]) -> dict:
    now = datetime.datetime.now().astimezone()
    date_str = now.strftime("%Y-%m-%d")
    released_at = now.isoformat(timespec="seconds")

    data = json.loads(VERSION_FILE.read_text(encoding="utf-8"))
    old_build = str(data.get("build") or "")
    prefix = now.strftime("%Y%m%d")
    seq = 1
    if old_build.startswith(prefix + "."):
        try:
            seq = int(old_build.split(".", 1)[1]) + 1
        except ValueError:
            seq = 1
    new_build = f"{prefix}.{seq}"

    entry = {
        "version": version,
        "build": new_build,
        "date": date_str,
        "title": title,
        "changes": changes,
    }
    history = [h for h in data.get("history", []) if h.get("version") != version]
    history.insert(0, entry)

    data["version"] = version
    data["build"] = new_build
    data["released_at"] = released_at
    data["history"] = history
    VERSION_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Prepend to CHANGELOG.md while keeping all prior sections verbatim
    existing = CHANGELOG_FILE.read_text(encoding="utf-8") if CHANGELOG_FILE.is_file() else ""
    bullet_lines = "\n".join(f"- {c}" for c in changes)
    new_section = f"## v{version} ({date_str}) — {title}\n{bullet_lines}\n\n"

    marker = f"## v{version} "
    if marker not in existing:
        parts = existing.split("\n## ", 1)
        header = (
            "# JARVIS AI — Update & Version History\n\n"
            f"Current Version: **v{version}** (Build `{new_build}`)  \n"
            f"Main Folder: `{ROOT}`\n\n"
        )
        tail = ("## " + parts[1]) if len(parts) > 1 else ""
        CHANGELOG_FILE.write_text(header + new_section + tail, encoding="utf-8")

    return data


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python app/bump_version.py <version> <title> <change1> [change2 ...]")
        raise SystemExit(1)
    result = bump_version(sys.argv[1], sys.argv[2], sys.argv[3:])
    print(f"Bumped to v{result['version']} (Build {result['build']}) — {len(result['history'])} history entries")
