"""Vertical cut: square picture centred, text above and below.

Not a centre-crop of the 16:9 master and not a blurred fill — the square keeps
its own framing, and the type does the work on the black bands.
"""
from __future__ import annotations

import os
from typing import List, Sequence

from PIL import Image, ImageDraw

from . import cards, ff


def _end_card(ep, w: int, h: int, out: str) -> str:
    pal = cards.Palette(ep.branding)
    im = Image.new("RGB", (w, h), (12, 13, 14))
    d = ImageDraw.Draw(im)
    d.line([(w / 2 - 60, h * 0.42), (w / 2 + 60, h * 0.42)], fill=pal.gold[:3], width=3)
    y = int(h * 0.45)
    for text, size, bold, fill in [
        ((ep.branding or {}).get("line1", "REAL CHINA"), 68, True, (238, 235, 228)),
        ((ep.branding or {}).get("line3", ""), 26, False, (168, 165, 158)),
        ((ep.branding or {}).get("line2", ""), 26, False, pal.gold[:3]),
    ]:
        if not text:
            continue
        d.text((w / 2, y), text, font=cards.font(size, bold), fill=fill, anchor="ma")
        y += size + 30
    im.save(out)
    return out


def build(ep, force: bool = False, dry_run: bool = False) -> str:
    spec = ep.shorts or {}
    if not spec.get("beats"):
        raise ValueError("no `shorts.beats` in the manifest")
    w, h = (int(v) for v in spec.get("size", [1080, 1920]))
    sq_y = int(spec.get("square_y", 470))
    os.makedirs(ep.build, exist_ok=True)

    beats = spec["beats"]
    total = max(float(b["end"]) for b in beats) + float(spec.get("end_seconds", 3.5))
    parts: List[str] = []

    for i, beat in enumerate(beats):
        t0, t1 = float(beat["start"]), float(beat["end"])
        dur = round(t1 - t0, 3)
        out = os.path.join(ep.build, f"{ep.slug}_s{i:02d}.mp4")
        if os.path.exists(out) and not force:
            parts.append(out)
            continue

        ov = os.path.join(ep.build, f"{ep.slug}_ov{i:02d}.png")
        cards.shorts_overlay(
            ep,
            (w, h),
            sq_y,
            kickers=[spec.get("kicker", "")],
            title=spec.get("title_lines", []),
            big=str(beat.get("big", "")),
            caption=str(beat.get("caption", "")),
            out_path=ov,
        )

        src = ep.source_path(beat["src"])
        # Prefer an explicit per-beat vf; otherwise inherit the source's
        # custom_vf so shorts get the same watermark/burn-in cleanup as the
        # main timeline instead of pulling raw frames.
        vf = beat.get("vf", "") or (ep.custom_vf or {}).get(beat["src"], "")
        chain = (
            vf
            + f"scale={w}:{sq_y}:force_original_aspect_ratio=increase,"
            + f"crop={w}:{sq_y}:(iw-{w})/2:(ih-{sq_y})/2,"
            + f"{ep.grade},fps={ep.fps},setsar=1,format=yuv420p"
        )
        fc = (
            f"color=c=0x0c0d0e:s={w}x{h}:r={ep.fps}:d={dur}[bg];"
            f"[0:v]{chain}[sq];"
            f"[bg][sq]overlay=0:{sq_y}:shortest=1[base];"
            f"[base][2:v]overlay=0:0:shortest=1[vout]"
        )
        args = [
            "-ss", str(beat.get("ss", 0)), "-t", str(dur), "-i", src,
            "-f", "lavfi", "-t", str(dur), "-i", "anullsrc=r=48000:cl=mono",
            "-loop", "1", "-t", str(dur), "-i", ov,
            "-filter_complex", fc, "-map", "[vout]", "-map", "1:a",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
            "-r", str(ep.fps), "-c:a", "aac", "-b:a", "128k", "-shortest", out,
        ]
        if dry_run:
            print(" ".join(args))
        else:
            ff.run(args, label=f"short beat {i}")
        parts.append(out)

    end_dur = round(total - max(float(b["end"]) for b in beats), 3)
    end_png = os.path.join(ep.build, "short_endcard.png")
    end_out = os.path.join(ep.build, f"{ep.slug}_s_end.mp4")
    if not os.path.exists(end_out) or force:
        _end_card(ep, w, h, end_png)
        ff.run(
            ["-loop", "1", "-t", str(end_dur), "-i", end_png,
             "-f", "lavfi", "-t", str(end_dur), "-i", "anullsrc=r=48000:cl=mono",
             "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p",
             "-r", str(ep.fps), "-c:a", "aac", "-b:a", "128k", "-shortest", end_out],
            label="short endcard",
        )
    parts.append(end_out)

    listing = os.path.join(ep.build, f"{ep.slug}_short_list.txt")
    with open(listing, "w", encoding="utf-8") as fh:
        for p in parts:
            fh.write("file '%s'\n" % p.replace("\\", "/"))
    silent = os.path.join(ep.build, f"{ep.slug}_short_silent.mp4")
    ff.run(["-f", "concat", "-safe", "0", "-i", listing, "-c", "copy", silent], label="short concat")

    vo_items: Sequence[dict] = spec.get("vo") or []
    if not vo_items:
        raise ValueError("no `shorts.vo` entries — the cut would ship silent")
    inputs, filt, mix = [], [], []
    for i, item in enumerate(vo_items):
        path = os.path.join(ep.base, item["path"]) if item.get("path") else os.path.join(ep.base, "vo", "short", f"{item['id']}.wav")
        if not os.path.exists(path):
            raise FileNotFoundError(f"short VO {item['id']} missing at {path}")
        inputs += ["-i", path]
        ms = int(round(float(item.get("start", 0)) * 1000))
        filt.append(f"[{i + 1}:a]aresample=48000,volume=1.0,adelay={ms}|{ms}[a{i}]")
        mix.append(f"[a{i}]")
    loud = (ep.mix or {}).get("loudnorm", "I=-14:TP=-1.5:LRA=11")
    fc = ";".join(filt) + ";" + "".join(mix) + f"amix=inputs={len(vo_items)}:normalize=0:duration=longest[m];[m]loudnorm={loud},apad[vo]"

    out = os.path.join(ep.base, spec.get("output") or f"{ep.slug}_Shorts_{w}x{h}.mp4")
    ff.run(
        ["-i", silent] + inputs + ["-filter_complex", fc, "-map", "0:v", "-map", "[vo]",
                                   "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", str(total), out],
        label="short mix",
    )
    info = ff.probe(out)
    print(f"DONE {out}\n     {info['width']}x{info['height']} {info['duration']:.2f}s")
    return out
