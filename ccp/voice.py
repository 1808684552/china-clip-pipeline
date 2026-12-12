"""Voice-over: fetch what you have, normalise its pace, and report its length.

The pipeline does not synthesise speech. It assumes you already produced one
audio file per script line (your own recording, or any TTS you like) and gives
you a URL field so the wavs can be pulled down in one go.
"""
from __future__ import annotations

import json
import os
import urllib.request
from typing import Dict

from . import ff
from .config import Episode


def _fetch(url: str, dest: str) -> None:
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with urllib.request.urlopen(url, timeout=180) as resp, open(dest, "wb") as fh:
        fh.write(resp.read())


def prep(ep: Episode, tempo: float = 1.0, force: bool = False) -> Dict[str, float]:
    """Download `url` for each line, apply atempo, write vo/durs.json."""
    raw_dir = os.path.join(ep.base, "vo", "raw")
    seg_dir = os.path.join(ep.base, "vo")
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(seg_dir, exist_ok=True)

    durs: Dict[str, float] = {}
    for line in ep.lines:
        target = line.vo_path(ep.base) or os.path.join(seg_dir, f"{line.id}.wav")
        if os.path.exists(target) and not force:
            durs[line.id] = round(ff.duration(target), 2)
            print(f"  skip  {line.id:4s} {durs[line.id]:6.2f}s")
            continue
        if not line.url:
            raise ValueError(f"line {line.id} has neither a local wav at {target} nor a `url`")
        raw = os.path.join(raw_dir, f"{line.id}.wav")
        _fetch(line.url, raw)
        af = f"aresample=48000" if tempo == 1.0 else f"atempo={tempo},aresample=48000"
        ff.run(["-i", raw, "-af", af, "-ar", "48000", "-ac", "1", target], label=line.id)
        durs[line.id] = round(ff.duration(target), 2)
        print(f"  ok    {line.id:4s} {durs[line.id]:6.2f}s")

    meta = os.path.join(seg_dir, "durs.json")
    with open(meta, "w", encoding="utf-8") as fh:
        json.dump(durs, fh, indent=1)
    print(f"\ntotal VO {sum(durs.values()):.1f}s over {len(durs)} lines -> {meta}")

    longest_vo = sum(durs.values())
    spoken_span = (ep.lines[-1].start + durs.get(ep.lines[-1].id, 0)) if ep.lines else 0
    if longest_vo > ep.total_duration:
        print(
            f"warning: VO totals {longest_vo:.1f}s but the cut is {ep.total_duration:.1f}s. "
            "Either lengthen the edl, or raise `tempo`."
        )
    if spoken_span and abs(spoken_span - ep.total_duration) > 12:
        print(
            f"warning: last line ends at {spoken_span:.1f}s, picture ends at {ep.total_duration:.1f}s. "
            "Close the gap in the manifest rather than leaving a long silent tail."
        )
    return durs
