"""Command line entry point: `ccp <stage> <episode.yaml>`."""
from __future__ import annotations

import argparse
import os
import sys

from . import cards, ff, media, publish, shorts, timeline, voice
from .config import Episode


def _ep(path: str) -> Episode:
    if not os.path.exists(path):
        sys.exit(f"no such manifest: {path}")
    return Episode.load(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="ccp",
        description="china-clip-pipeline — source footage in, finished English episode out.",
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("doctor", help="check ffmpeg/ffprobe and optional dependencies")

    p = sub.add_parser("download", help="pull every `sources.*.url` into src/")
    p.add_argument("episode")
    p.add_argument("--force", action="store_true")
    p.add_argument("--cookies-from-browser", default="", help="e.g. chrome, if a site needs a login")

    p = sub.add_parser("inspect", help="probe sources, write contact sheets, suggest crops")
    p.add_argument("episode")
    p.add_argument("--no-thumbs", action="store_true")

    p = sub.add_parser("voice", help="fetch VO urls, apply tempo, write vo/durs.json")
    p.add_argument("episode")
    p.add_argument("--tempo", type=float, default=1.0)
    p.add_argument("--force", action="store_true")

    p = sub.add_parser("assets", help="draw corner bug, data cards, end card")
    p.add_argument("episode")

    p = sub.add_parser("build", help="cut/concat/mix/caption/final")
    p.add_argument("episode")
    p.add_argument("--stages", default="all",
                   help="comma list of: segments, concat, vo, subtitle, final (default: all)")
    p.add_argument("--force", action="store_true", help="re-render cached pieces")
    p.add_argument("--dry-run", action="store_true", help="print ffmpeg commands only")

    p = sub.add_parser("cover", help="frame + left vignette + big type")
    p.add_argument("episode")

    p = sub.add_parser("short", help="vertical card cut")
    p.add_argument("episode")
    p.add_argument("--force", action="store_true")
    p.add_argument("--dry-run", action="store_true")

    p = sub.add_parser("publish", help="write the upload sheet + json")
    p.add_argument("episode")

    args = ap.parse_args(argv)

    try:
        if args.cmd == "doctor":
            for line in ff.check_ffmpeg():
                print(line)
            try:
                import PIL  # noqa: F401
                print(f"[ok] Pillow {PIL.__version__}")
            except ImportError:
                print("[x] Pillow not installed — `pip install Pillow` (needed for cards and covers)")
            try:
                import yaml  # noqa: F401
                print("[ok] PyYAML")
            except ImportError:
                print("[x] PyYAML not installed — `pip install PyYAML`")
            try:
                import yt_dlp
                print(f"[ok] yt-dlp {yt_dlp.version.__version__}")
            except ImportError:
                print("[x] yt-dlp not installed — `pip install yt-dlp` (needed for download)")
            return 0

        ep = _ep(args.episode)

        if args.cmd == "download":
            media.download(ep, force=args.force, cookie_from_browser=args.cookies_from_browser)
        elif args.cmd == "inspect":
            media.inspect(ep, thumbs=not args.no_thumbs)
        elif args.cmd == "voice":
            voice.prep(ep, tempo=args.tempo, force=args.force)
        elif args.cmd == "assets":
            for path in cards.build_assets(ep):
                print(f"  ok    {path}")
        elif args.cmd == "build":
            stages = timeline.STAGES if args.stages == "all" else tuple(s.strip() for s in args.stages.split(","))
            timeline.build(ep, stages=stages, force=args.force, dry_run=args.dry_run)
        elif args.cmd == "cover":
            print(cards.cover(ep))
        elif args.cmd == "short":
            shorts.build(ep, force=args.force, dry_run=args.dry_run)
        elif args.cmd == "publish":
            for path in publish.write(ep):
                print(f"  ok    {path}")
        return 0
    except (RuntimeError, ValueError, KeyError, FileNotFoundError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
