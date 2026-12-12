"""Source acquisition and source-level inspection.

`download` is a thin yt-dlp wrapper: one call per URL in the manifest, skipped if
the file is already there. `inspect` builds a contact sheet and prints the facts
you need before cutting (size, fps, duration, audio, suggested crop).
"""
from __future__ import annotations

import glob
import os
from typing import List

from . import ff
from .config import Episode


def download(ep: Episode, force: bool = False, cookie_from_browser: str = "") -> List[str]:
    from yt_dlp import YoutubeDL

    src_dir = os.path.join(ep.base, "src")
    os.makedirs(src_dir, exist_ok=True)

    opts = {
        "format": "bv*[height<=1080]+ba/b[height<=1080]/b",
        "merge_output_format": "mp4",
        "outtmpl": os.path.join(src_dir, "%(name)s.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "retries": 5,
        "concurrent_fragment_downloads": 4,
        # domestic CDNs are picky about the referer
        "http_headers": {"Referer": "https://www.bilibili.com/"},
    }
    if cookie_from_browser:
        opts["cookiesfrombrowser"] = (cookie_from_browser,)

    done, failed = [], []
    for alias, src in ep.sources.items():
        if not src.url:
            continue
        target = os.path.join(src_dir, f"{alias}.mp4")
        if os.path.exists(target) and os.path.getsize(target) > 3_000_000 and not force:
            print(f"  skip  {alias:8s} -> {os.path.basename(target)} (exists)")
            done.append(alias)
            continue
        print(f"  get   {alias:8s} {src.url}")
        o = dict(opts)
        o["outtmpl"] = os.path.join(src_dir, f"{alias}.%(ext)s")
        try:
            with YoutubeDL(o) as ydl:
                ydl.download([src.url])
            done.append(alias)
        except Exception as exc:  # noqa: BLE001 - report, do not abort the batch
            print(f"  FAIL  {alias:8s} {exc}")
            failed.append(alias)

    if failed:
        print("\nFailed: " + ", ".join(failed) + "\nRe-run to retry only the missing ones.")
    return done


def inspect(ep: Episode, thumbs: bool = True) -> None:
    src_dir = os.path.join(ep.base, "src")
    chk_dir = os.path.join(ep.base, "chk")
    os.makedirs(chk_dir, exist_ok=True)

    files = sorted(glob.glob(os.path.join(src_dir, "*.mp4")))
    if not files:
        print("nothing in src/ — run `ccp download` first")
        return

    print(f"{'alias':10s} {'size':>11s} {'fps':>6s} {'dur':>8s}  audio  crop")
    for path in files:
        name = os.path.basename(path)[:-4]
        info = ff.probe(path)
        crop = ff.detect_crop(path, seconds=min(6, max(0, info["duration"] / 3))) if info["duration"] > 8 else ""
        print(
            f"{name:10s} {info['width']}x{info['height']:<5d} {info['fps']:>6} "
            f"{info['duration']:>7.1f}s  {'yes' if info['has_audio'] else 'no ':5s}  {crop}"
        )
        if thumbs and info["duration"] > 0:
            out = os.path.join(chk_dir, f"sheet_{name}.jpg")
            per = max(1.0, info["duration"] / 12.0)
            vf = f"fps=1/{per:.3f},scale=480:-1,tile=4x3:padding=4:color=white"
            try:
                ff.run(["-i", path, "-vf", vf, "-frames:v", "1", "-q:v", "3", out], label=name)
            except RuntimeError as exc:
                print(f"  (contact sheet skipped: {str(exc).splitlines()[0]})")
    print(f"\ncontact sheets -> {chk_dir}")
