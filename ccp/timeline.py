"""Cut, grade, overlay, concat, mix, caption.

The order matters and is deliberate:

    segment (source + corner bug + optional data card)
      -> concat            (single uninterrupted picture)
        -> VO mix           (each line delayed to its start mark)
          -> loudnorm + burned-in subtitles   (one final re-encode)

Re-running is cheap: finished segments are reused unless --force is given, and
you can build any single stage on its own while iterating.
"""
from __future__ import annotations

import os
from typing import Dict, List, Optional

from . import ff, subtitle
from .config import Episode, Segment

STAGES = ("segments", "concat", "vo", "subtitle", "final")


def _normalise(ep: Episode, extra_vf: str = "") -> str:
    """Whatever the source looks like, land on WxH@fps with a sane aspect."""
    return (
        extra_vf
        + f"scale=-2:{ep.height},crop={ep.width}:{ep.height}:(iw-{ep.width})/2:0,"
        + f"{ep.grade},fps={ep.fps},setsar=1,format=yuv420p"
    )


def segment_cmd(ep: Episode, index: int, seg: Segment, corner: str, card_path: Optional[str], has_audio: bool) -> List[str]:
    out = os.path.join(ep.build, f"{ep.slug}_{index:02d}.mp4")
    args = ["-ss", str(seg.ss), "-t", str(seg.dur), "-i", ep.source_path(seg.src), "-i", corner]
    inputs = 2
    if card_path:
        args += ["-i", card_path]
        inputs += 1
    if not has_audio:
        args += ["-f", "lavfi", "-t", str(seg.dur), "-i", "anullsrc=r=48000:cl=stereo"]
        inputs += 1

    chain = _normalise(ep, ep.custom_vf.get(seg.src, ""))
    fc = f"[0:v]{chain}[bg];[bg][1:v]overlay=0:0[v1];"
    if card_path:
        x, y = seg.card_at
        fc += (
            f"[v1][2:v]overlay={x}:{y}:enable='between(t,{seg.card_delay},"
            f"{max(seg.card_delay, seg.dur - seg.card_tail)})'[vout]"
        )
    else:
        fc += "[v1]null[vout]"

    audio_idx = 0 if has_audio else inputs - 1
    bed = float((ep.mix or {}).get("bed_volume", 0.12))
    args += [
        "-filter_complex", fc,
        "-map", "[vout]", "-map", f"{audio_idx}:a:0",
        "-af", f"volume={bed}", "-ac", "2", "-ar", "48000",
        "-c:a", "aac", "-b:a", "192k",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
        "-r", str(ep.fps), "-t", str(seg.dur), out,
    ]
    return args


def render_segments(ep: Episode, force: bool = False, dry_run: bool = False, only: Optional[range] = None) -> List[str]:
    os.makedirs(ep.build, exist_ok=True)
    corner = os.path.join(ep.build, "frame.png")
    if not os.path.exists(corner):
        raise FileNotFoundError("build/frame.png missing — run `ccp assets` first")
    audio_cache: Dict[str, bool] = {}
    made = []

    for i, seg in enumerate(ep.edl):
        if only is not None and i not in only:
            continue
        out = os.path.join(ep.build, f"{ep.slug}_{i:02d}.mp4")
        src = ep.source_path(seg.src)
        if src not in audio_cache:
            info = ff.probe(src)
            audio_cache[src] = info["has_audio"]
            if seg.ss + seg.dur > info["duration"] + 0.05:
                print(
                    f"  warn  segment {i:02d} {seg.src}@{seg.ss}+{seg.dur}s runs past "
                    f"the {info['duration']:.1f}s source — the tail will freeze or fail"
                )
        card = os.path.join(ep.build, seg.card) if seg.card else None
        if card and not os.path.exists(card):
            raise FileNotFoundError(f"card {seg.card} not built — run `ccp assets`")
        if os.path.exists(out) and not force:
            made.append(out)
            continue
        args = segment_cmd(ep, i, seg, corner, card, audio_cache[src])
        if dry_run:
            print(" ".join(args))
        else:
            ff.run(args, label=f"segment {i:02d} ({seg.src}@{seg.ss})")
            print(f"  seg {i:02d}  {seg.src:8s} {seg.ss:7.1f}s +{seg.dur:4.1f}s  {seg.card or ''}")
        made.append(out)
    return made


def render_endcard(ep: Episode, force: bool = False, dry_run: bool = False) -> str:
    png = os.path.join(ep.build, "endcard.png")
    if not os.path.exists(png):
        raise FileNotFoundError("build/endcard.png missing — run `ccp assets` first")
    out = os.path.join(ep.build, f"{ep.slug}_end.mp4")
    if os.path.exists(out) and not force:
        return out
    dur = ep.endcard_seconds
    args = [
        "-loop", "1", "-t", str(dur), "-i", png,
        "-f", "lavfi", "-t", str(dur), "-i", "anullsrc=r=48000:cl=stereo",
        "-vf", f"fps={ep.fps},setsar=1,format=yuv420p",
        "-map", "0:v", "-map", "1:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-c:a", "aac", "-b:a", "192k", "-t", str(dur), out,
    ]
    if dry_run:
        print(" ".join(args))
    else:
        ff.run(args, label="endcard")
    return out


def concat(ep: Episode, segments: List[str], endcard: str, force: bool = False, dry_run: bool = False) -> str:
    out = os.path.join(ep.build, f"{ep.slug}_cut.mp4")
    if os.path.exists(out) and not force:
        return out
    listing = os.path.join(ep.build, f"{ep.slug}_list.txt")
    with open(listing, "w", encoding="utf-8") as fh:
        for p in segments + [endcard]:
            fh.write("file '%s'\n" % p.replace("\\", "/"))
    args = [
        "-f", "concat", "-safe", "0", "-i", listing,
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-c:a", "aac", "-b:a", "192k", "-r", str(ep.fps), "-t", str(ep.total_duration), out,
    ]
    if dry_run:
        print(" ".join(args))
    else:
        ff.run(args, label="concat")
    return out


def mix_vo(ep: Episode, dry_run: bool = False) -> str:
    """One mono bed of all lines, each delayed to its start mark, padded to full runtime."""
    out = os.path.join(ep.build, f"{ep.slug}_vo.wav")
    args: List[str] = []
    fc = ""
    for i, line in enumerate(ep.lines):
        path = line.vo_path(ep.base)
        if not os.path.exists(path):
            raise FileNotFoundError(f"VO for {line.id} missing at {path}")
        args += ["-i", path]
        ms = int(round(line.start * 1000))
        fc += (
            f"[{i}:a]aresample=48000,adelay={ms}|{ms},apad,"
            f"atrim=0:{ep.total_duration},asetpts=N/SR/TB[v{i}];"
        )
    if ep.lines:
        fc += "".join(f"[v{i}]" for i in range(len(ep.lines)))
        fc += f"amix=inputs={len(ep.lines)}:normalize=0:dropout_transition=0[aout]"
    else:
        raise ValueError("no lines in manifest — nothing to mix")
    args += ["-filter_complex", fc, "-map", "[aout]", "-ac", "1", "-ar", "48000",
             "-t", str(ep.total_duration), out]
    if dry_run:
        print(" ".join(args))
    else:
        ff.run(args, label="vo mix")
    return out


def build_final(ep: Episode, cut: str, vo: str, srt: str, dry_run: bool = False) -> str:
    out = ep.out_path("1080p" if (ep.width, ep.height) == (1920, 1080) else f"{ep.width}x{ep.height}")
    weights = float((ep.mix or {}).get("vo_weight", 2.4))
    loud = (ep.mix or {}).get("loudnorm", "I=-14:TP=-1.5:LRA=11")
    subs = (
        f"[1:a]aformat=channel_layouts=stereo[vos];"
        f"[0:a][vos]amix=inputs=2:normalize=0:weights=1 {weights}:dropout_transition=0[am0];"
        f"[am0]loudnorm={loud},aformat=sample_rates=48000:channel_layouts=stereo[am];"
        f"[0:v]subtitles={os.path.basename(srt)}:force_style='{ep.subtitle_style()}'[v]"
    )
    args = [
        "-i", cut, "-i", vo,
        "-filter_complex", subs,
        "-map", "[v]", "-map", "[am]",
        "-c:v", "libx264", "-preset", "slow", "-crf", "19", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
        "-t", str(ep.total_duration), out,
    ]
    if dry_run:
        print(" ".join(args))
    else:
        # subtitles filter resolves relative to cwd, so run inside build/
        ff.run(args, label="final", cwd=ep.build)
    return out


def build(ep: Episode, stages=STAGES, force: bool = False, dry_run: bool = False) -> str:
    stages = tuple(stages)
    for stage in stages:
        if stage not in STAGES:
            raise ValueError(f"unknown stage '{stage}' (known: {', '.join(STAGES)})")

    segments: List[str] = []
    if "segments" in stages:
        segments = render_segments(ep, force=force, dry_run=dry_run)
        segments.append(render_endcard(ep, force=force, dry_run=dry_run))
    if "concat" in stages:
        if not segments:
            segments = [os.path.join(ep.build, f"{ep.slug}_{i:02d}.mp4") for i in range(len(ep.edl))]
            segments.append(os.path.join(ep.build, f"{ep.slug}_end.mp4"))
        cut = concat(ep, segments[: len(ep.edl)], segments[-1], force=force, dry_run=dry_run)
    else:
        cut = os.path.join(ep.build, f"{ep.slug}_cut.mp4")

    durs = {}
    if "vo" in stages:
        vo = mix_vo(ep, dry_run=dry_run)
    else:
        vo = os.path.join(ep.build, f"{ep.slug}_vo.wav")

    if "subtitle" in stages:
        import json

        meta = os.path.join(ep.base, "vo", "durs.json")
        if os.path.exists(meta):
            with open(meta, "r", encoding="utf-8") as fh:
                durs = json.load(fh)
        else:
            durs = {line.id: ff.duration(line.vo_path(ep.base)) for line in ep.lines}
        srt = subtitle.build_srt(ep, durs, max_chars=int((ep.subtitles or {}).get("max_chars", 62)))
        print(f"  srt   {srt}")
    else:
        srt = os.path.join(ep.build, f"{ep.slug}.srt")

    if "final" in stages:
        out = build_final(ep, cut, vo, srt, dry_run=dry_run)
        if not dry_run:
            info = ff.probe(out)
            mb = os.path.getsize(out) / 1e6
            print(f"\nDONE {out}\n     {info['width']}x{info['height']} {info['fps']}fps "
                  f"{info['duration']:.2f}s  {mb:.1f} MB")
        return out
    return cut
