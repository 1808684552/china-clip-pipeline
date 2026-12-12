"""Thin, explicit wrappers around ffmpeg / ffprobe.

Every binary lookup goes through :func:`which`, so the same code runs on Windows,
macOS and Linux without a hard-coded path.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from typing import Iterable, List, Optional

_CANDIDATES = {
    "ffmpeg": [
        r"E:\AI\tools\ffmpeg\bin\ffmpeg",
        "/opt/homebrew/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
        "/usr/bin/ffmpeg",
    ],
    "ffprobe": [
        r"E:\AI\tools\ffmpeg\bin\ffprobe",
        "/opt/homebrew/bin/ffprobe",
        "/usr/local/bin/ffprobe",
        "/usr/bin/ffprobe",
    ],
}


class BinaryMissing(RuntimeError):
    pass


def which(tool: str) -> str:
    """Resolve ffmpeg/ffprobe: env var, then PATH, then a few usual install spots."""
    env_key = "FFMPEG_BIN" if tool == "ffmpeg" else "FFPROBE_BIN"
    override = os.environ.get(env_key)
    if override:
        if os.path.isfile(override):
            return override
        if os.path.isdir(override):
            found = shutil.which(tool, path=override)
            if found:
                return found
        raise BinaryMissing(f"{env_key}={override} does not resolve to a usable {tool}")

    found = shutil.which(tool)
    if found:
        return found

    for cand in _CANDIDATES[tool]:
        for ext in ("", ".exe"):
            if os.path.isfile(cand + ext):
                return cand + ext

    raise BinaryMissing(
        f"{tool} not found. Install it and either put it on PATH or set "
        f"{env_key} to the executable (e.g. FFMPEG_BIN=/usr/local/bin/ffmpeg)."
    )


def run(args: Iterable[str], label: str = "", cwd: Optional[str] = None, quiet: bool = True) -> subprocess.CompletedProcess:
    """Run ffmpeg with -y -v error. Raises with the tail of stderr on failure."""
    cmd = [which("ffmpeg"), "-y", "-v", "error"] + list(args)
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip()[-2000:]
        raise RuntimeError(f"ffmpeg failed{f' ({label})' if label else ''}:\n{tail}")
    if not quiet and proc.stderr:
        print(proc.stderr, file=sys.stderr)
    return proc


def probe(path: str) -> dict:
    """Return {width, height, fps, duration, has_audio} for the first video stream."""
    proc = subprocess.run(
        [
            which("ffprobe"),
            "-v", "error",
            "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration",
            "-of", "json",
            path,
        ],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {path}:\n{proc.stderr[-1000:]}")
    data = json.loads(proc.stdout or "{}")
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), {})
    has_audio = any(s.get("codec_type") == "audio" for s in data.get("streams", []))
    num, _, den = (v.get("r_frame_rate") or "0/1").partition("/")
    fps = round(float(num) / float(den or 1), 3) if float(den or 1) else 0.0
    return {
        "width": int(v.get("width", 0)),
        "height": int(v.get("height", 0)),
        "fps": fps,
        "duration": round(float(data.get("format", {}).get("duration", 0) or 0), 3),
        "has_audio": has_audio,
    }


def duration(path: str) -> float:
    proc = subprocess.run(
        [which("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {path}:\n{proc.stderr[-800:]}")
    return float((proc.stdout or "0").strip() or 0)


def detect_crop(path: str, seconds: float = 12.0) -> str:
    """Run cropdetect for a stretch of the file and return the last 'crop=W:H:X:Y' hit.

    Useful for finding the letterbox/letterbox-free region of a source before
    you decide what to cut.
    """
    proc = subprocess.run(
        [
            which("ffmpeg"), "-hide_banner", "-y", "-v", "info",
            "-ss", str(seconds), "-t", "10", "-i", path,
            "-vf", "cropdetect=24:16:0", "-frames:v", "120", "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
    )
    last = ""
    for line in (proc.stderr or "").splitlines():
        if "crop=" in line:
            last = line[line.index("crop="):].split()[0].strip()
    return last


def check_ffmpeg() -> List[str]:
    """Return a short human-readable report used by `ccp doctor`."""
    lines = []
    for tool in ("ffmpeg", "ffprobe"):
        try:
            path = which(tool)
        except BinaryMissing as exc:
            lines.append(f"[x] {tool}: {exc}")
            continue
        proc = subprocess.run([path, "-version"], capture_output=True, text=True)
        first = (proc.stdout or "").splitlines()[0] if proc.stdout else "?"
        lines.append(f"[ok] {tool}: {path}")
        lines.append(f"     {first}")
    return lines
