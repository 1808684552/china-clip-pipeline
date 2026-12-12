"""Turn the manifest into the exact strings an upload form expects.

Nothing here touches the network or an account: it writes a human-readable sheet
and a machine-readable JSON next to the episode, so the copy is reviewed before
anyone pastes it into a form.
"""
from __future__ import annotations

import json
import os
from typing import Dict, List

from .config import Episode


def _clock(seconds: float) -> str:
    m, s = divmod(int(round(seconds)), 60)
    return f"{m}:{s:02d}"


def chapters(ep: Episode) -> List[Dict[str, str]]:
    raw = (ep.publish or {}).get("chapters") or []
    if raw:
        out = []
        for item in raw:
            if isinstance(item, (list, tuple)):
                out.append({"time": str(item[0]), "label": str(item[1])})
            else:
                out.append({"time": str(item["time"]), "label": str(item["label"])})
        return out
    # fall back to the script itself: every line becomes a chapter
    return [{"time": _clock(line.start), "label": line.text.split(".")[0][:72]} for line in ep.lines]


def description(ep: Episode) -> str:
    p = ep.publish or {}
    parts = [p.get("description", "").strip()]
    ch = chapters(ep)
    if ch:
        parts.append("Chapters:\n" + "\n".join(f"{c['time']} {c['label']}" for c in ch))
    credits = ep.attribution()
    if credits:
        parts.append("Footage and references:\n" + credits)
    return "\n\n".join(p for p in parts if p)


def metadata(ep: Episode) -> Dict:
    p = ep.publish or {}
    credit = ep.attribution()
    uncredited = ep.unresolved_sources()
    return {
        "slug": ep.slug,
        "title": p.get("title") or ep.title,
        "runtime_seconds": ep.total_duration,
        "visibility": p.get("visibility", "private"),
        "description": description(ep),
        "tags": p.get("tags") or [],
        "chapters": chapters(ep),
        "attribution": credit,
        "sources_without_licence": uncredited,
        "thumbnail": p.get("thumbnail", ""),
        "made_for_kids": bool(p.get("made_for_kids", False)),
    }


def write(ep: Episode) -> List[str]:
    data = metadata(ep)
    md_path = os.path.join(ep.base, f"{ep.slug}_publish.md")
    js_path = os.path.join(ep.base, f"{ep.slug}_publish.json")

    with open(js_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)

    lines = [
        f"# {data['title']}",
        "",
        f"- slug: `{data['slug']}`",
        f"- runtime: {_clock(data['runtime_seconds'])} ({data['runtime_seconds']:.1f}s)",
        f"- visibility: **{data['visibility']}**",
        f"- made for kids: {data['made_for_kids']}",
        "",
        "## Description",
        "",
        data["description"],
        "",
        "## Tags",
        "",
        ", ".join(data["tags"]) or "(none)",
        "",
    ]
    if data["sources_without_licence"]:
        lines += [
            "## Before you publish",
            "",
            "These sources have no recorded licence or permission:",
            "",
        ]
        lines += [f"- `{alias}`" for alias in data["sources_without_licence"]]
        lines += ["", "Fill in `license:` in the manifest, or do not publish this cut.", ""]

    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))
    return [md_path, js_path]
