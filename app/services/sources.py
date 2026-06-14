"""
Read-only corpus browser (Execution PRD section 13.2 screen 8).

Lets a reviewer open the raw synthetic sources and confirm the cross-source joins are real --
that the demo isn't smoke and mirrors. Reads straight from /data; no embeddings involved.
"""
from __future__ import annotations

import json

from app.config import settings


def _load(name: str):
    return json.loads((settings.data_dir / name).read_text())


def list_source(source_type: str, q: str | None = None) -> list[dict]:
    items: list[dict] = []
    if source_type == "issue_tracker":
        for t in _load("issue_tracker.json"):
            items.append({"document_id": f"issue_tracker/{t['id']}", "title": t["title"],
                          "body": t["description"], "meta": f"{t['service']} · {t['status']} · sprint {t['sprint']}"})
    elif source_type == "slack":
        for m in _load("slack_archive.json"):
            items.append({"document_id": f"slack/{m['id']}", "title": f"{m['channel']} · {m['user']}",
                          "body": m["text"], "meta": m["ts"]})
    elif source_type == "git_log":
        for c in _load("git_log.json"):
            items.append({"document_id": f"git_log/{c['sha']}", "title": f"{c['sha']} · {c['service']}",
                          "body": c["message"], "meta": c["date"]})
    elif source_type == "wiki":
        for path in sorted((settings.data_dir / "wiki").glob("*.md")):
            raw = path.read_text()
            title = raw.splitlines()[0].lstrip("# ").strip() if raw else path.stem
            items.append({"document_id": f"wiki/{path.stem}", "title": title, "body": raw, "meta": "wiki"})
    else:
        return []

    if q:
        ql = q.lower()
        items = [it for it in items if ql in it["title"].lower() or ql in it["body"].lower()]
    return items
