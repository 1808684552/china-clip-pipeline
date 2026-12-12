"""Split script lines into subtitle cards, timed by the spoken length of each line."""
from __future__ import annotations

import os
from typing import Dict, List, Sequence

from .config import Episode


def timestamp(t: float) -> str:
    t = max(0.0, t)
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    return "%02d:%02d:%06.3f" % (h, m, s)


def chunks(text: str, max_chars: int = 62) -> List[str]:
    """Greedy sentence packing: keep whole sentences when they fit, split when they do not."""
    parts, cur = [], ""
    for sentence in text.replace(" - ", ", ").split(". "):
        sentence = sentence.strip()
        if not sentence:
            continue
        candidate = (cur + " " + sentence).strip()
        if len(candidate) <= max_chars or not cur:
            cur = candidate
        else:
            parts.append(cur + ".")
            cur = sentence
    if cur:
        parts.append(cur if cur.endswith(".") else cur + ".")
    return parts


def build_srt(ep: Episode, durs: Dict[str, float], max_chars: int = 62, gap: float = 0.05) -> str:
    """Write build/<slug>.srt. Each line's audio length is shared out by character count."""
    os.makedirs(ep.build, exist_ok=True)
    out = os.path.join(ep.build, f"{ep.slug}.srt")

    n = 1
    with open(out, "w", encoding="utf-8") as fh:
        for line in ep.lines:
            spoken = durs.get(line.id)
            if not spoken:
                continue
            pieces = chunks(line.text, max_chars=max_chars)
            total_chars = sum(len(c) for c in pieces) or 1
            t = line.start
            for piece in pieces:
                hold = spoken * len(piece) / total_chars
                fh.write(
                    "%d\n%s --> %s\n%s\n\n"
                    % (
                        n,
                        timestamp(t - gap).replace(".", ","),
                        timestamp(t + hold - 0.02).replace(".", ","),
                        piece,
                    )
                )
                n += 1
                t += hold
    return out


def storyboard(ep: Episode, durs: Sequence[float] = ()) -> str:
    """A quick `start  len  text` table, handy when you are still placing VO."""
    rows = ["  start   len   line  text"]
    for i, line in enumerate(ep.lines):
        length = durs[i] if i < len(durs) else float("nan")
        rows.append(f"  {line.start:6.1f} {length:5.2f}s  {line.id:4s}  {line.text[:60]}")
    return "\n".join(rows)
