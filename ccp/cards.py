"""Every still asset the episode needs: corner bug, data cards, end card, cover, Shorts overlay.

All of it is drawn with Pillow from the manifest, so a card is data, not a PNG
someone has to redo in Photoshop.
"""
from __future__ import annotations

import os
from typing import Iterable, List, Optional, Sequence, Tuple

from PIL import Image, ImageDraw, ImageEnhance, ImageFont

from . import ff
from .config import Episode

# ---------------------------------------------------------------- fonts


_SERIF = {
    False: [
        r"C:\Windows\Fonts\georgia.ttf",
        "/System/Library/Fonts/Supplemental/Georgia.ttf",
        "/usr/share/fonts/truetype/msttcorefonts/Georgia.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "/usr/share/fonts/TTF/DejaVuSerif.ttf",
    ],
    True: [
        r"C:\Windows\Fonts\georgiab.ttf",
        "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
        "/usr/share/fonts/truetype/msttcorefonts/Georgia_Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSerif-Bold.ttf",
    ],
}
_cache: dict = {}


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    key = (size, bold)
    if key in _cache:
        return _cache[key]
    for path in _SERIF[bold]:
        if os.path.exists(path):
            try:
                f = ImageFont.truetype(path, size)
                _cache[key] = f
                return f
            except OSError:
                continue
    f = ImageFont.load_default(size) if hasattr(ImageFont, "load_default") else ImageFont.load_default()
    _cache[key] = f
    return f


def _fit(d: ImageDraw.ImageDraw, text: str, size: int, bold: bool, max_w: int) -> ImageFont.FreeTypeFont:
    """Shrink until the string fits — stops long numbers from spilling out of the panel."""
    while size > 12:
        f = font(size, bold)
        if d.textlength(text, font=f) <= max_w:
            return f
        size -= 2
    return font(12, bold)


# ---------------------------------------------------------------- palette


def _rgba(value, default=(240, 237, 230, 240)) -> Tuple[int, int, int, int]:
    if not value:
        return default
    if len(value) == 3:
        return tuple(value) + (240,)
    return tuple(value)


class Palette:
    def __init__(self, branding: dict):
        b = branding or {}
        self.ink = _rgba(b.get("ink"), (240, 237, 230, 240))
        self.gold = _rgba(b.get("gold"), (196, 172, 120, 235))
        self.dim = _rgba(b.get("dim"), (214, 210, 202, 225))
        self.grey = _rgba(b.get("grey"), (150, 146, 140, 220))
        self.panel = tuple(b.get("panel", (12, 13, 14))) + (b.get("panel_alpha", 180),)


# ---------------------------------------------------------------- primitives


def _panel(w: int, h: int, pal: Palette, alpha: Optional[int] = None):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fill = pal.panel if alpha is None else pal.panel[:3] + (alpha,)
    d.rectangle([0, 0, w - 1, h - 1], fill=fill)
    d.rectangle([0, 0, 8, h - 1], fill=pal.gold)
    return img, d


def _spaced(d: ImageDraw.ImageDraw, xy, text: str, f, fill, gap: float, anchor="la"):
    """Letter-spaced small caps, the look used for kickers and card titles."""
    x, y = xy
    total = sum(d.textlength(ch, font=f) + gap for ch in text) - gap
    if anchor[0] == "m":
        x -= total / 2
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill)
        x += d.textlength(ch, font=f) + gap


# ---------------------------------------------------------------- card types


def _card_stat(spec: dict, pal: Palette) -> Image.Image:
    w, h = int(spec.get("w", 680)), int(spec.get("h", 340))
    img, d = _panel(w, h, pal)
    big = str(spec.get("big", ""))
    d.text((46, 34), spec.get("small", ""), font=font(26, True), fill=pal.gold)
    fb = _fit(d, big, int(spec.get("big_size", max(40, int(h * 0.28)))), True, w - 92)
    d.text((44, 84), big, font=fb, fill=pal.ink)
    note_y = 84 + fb.size + 26
    d.text((46, note_y), spec.get("note", ""), font=font(34), fill=pal.dim)
    return img


def _card_bars(spec: dict, pal: Palette) -> Image.Image:
    rows = spec.get("rows") or []
    w = int(spec.get("w", 1020))
    row_h = int(spec.get("row_h", 128))
    h = int(spec.get("h", 140 + row_h * len(rows)))
    img, d = _panel(w, h, pal, spec.get("alpha", 182))
    _spaced(d, (46, 22), spec.get("title", ""), font(26, True), pal.gold, 1.4)

    label_w = int(spec.get("label_w", 400))
    value_w = int(spec.get("value_w", 250))
    bar_x = label_w
    bar_w = w - bar_x - value_w
    y = int(spec.get("top", 88))
    for row in rows:
        hot = bool(row.get("highlight"))
        lab = _fit(d, str(row.get("label", "")), 26, hot, label_w - 30)
        d.text((46, y + 12), str(row.get("label", "")), font=lab,
               fill=pal.gold if hot else pal.ink)
        bw = max(6, int(bar_w * float(row.get("ratio", 1.0))))
        d.rectangle(
            [bar_x, y + 8, bar_x + bw, y + 44],
            fill=pal.gold if hot else pal.grey,
        )
        val = str(row.get("value", ""))
        fv = _fit(d, val, 44, True, value_w - 16)
        d.text((w - 40, y - 4), val, font=fv, fill=pal.gold if hot else pal.ink, anchor="ra")
        if row.get("note"):
            d.text((bar_x, y + 52), row["note"], font=font(24), fill=pal.grey)
        y += row_h

    if spec.get("footnote"):
        d.text((46, h - 40), spec["footnote"], font=font(26), fill=pal.dim)
    return img


def _card_columns(spec: dict, pal: Palette) -> Image.Image:
    bars = spec.get("bars") or []
    w = int(spec.get("w", 1000))
    h = int(spec.get("h", 560))
    img, d = _panel(w, h, pal, spec.get("alpha", 184))
    _spaced(d, (46, 22), spec.get("title", ""), font(26, True), pal.gold, 1.2)
    if spec.get("subtitle"):
        d.text((46, 74), spec["subtitle"], font=font(26), fill=pal.dim)

    base = int(spec.get("baseline", h * 0.6))
    peak = max([abs(float(b.get("amount", 0))) for b in bars] or [1]) or 1
    span = int(spec.get("bar_span", 150))
    step = int((w - 140) / max(1, len(bars)))
    x = int(spec.get("left", 80))
    top_limit = int(spec.get("top", 150 if spec.get("subtitle") else 96))
    room = max(40, base - top_limit)

    for b in bars:
        amount = float(b.get("amount", 0))
        up = amount >= 0
        col = pal.gold if b.get("highlight") else pal.grey
        bh = max(8, int(room * abs(amount) / peak))
        label = str(b.get("label", ""))
        value = str(b.get("value", ""))
        fv = _fit(d, value, 40, True, span - 24)
        if up:
            top = base - bh
            d.rectangle([x, top, x + span, base], fill=col)
            # value sits inside the bar so tall bars never collide with the subtitle
            if bh > 64:
                d.text((x + 12, top + 12), value, font=fv, fill=(250, 248, 243))
            else:
                d.text((x + 12, top - fv.size - 12), value, font=fv, fill=pal.gold)
            d.text((x, base + 14), label, font=font(28, True), fill=pal.dim)
        else:
            d.rectangle([x, base, x + span, base + bh], fill=col)
            d.text((x + 12, base + 12), value, font=fv, fill=pal.ink)
            d.text((x, base - 40), label, font=font(28, True), fill=pal.dim)
        x += step

    d.line([(46, base), (w - 40, base)], fill=pal.grey[:3] + (210,), width=2)
    if spec.get("unit"):
        d.text((46, h - 44), spec["unit"], font=font(26), fill=pal.grey)
    return img


def _card_lines(spec: dict, pal: Palette) -> Image.Image:
    w, h = int(spec.get("w", 820)), int(spec.get("h", 380))
    img, d = _panel(w, h, pal, spec.get("alpha", 184))
    _spaced(d, (46, 30), spec.get("title", ""), font(26, True), pal.gold, 1.2)
    big = str(spec.get("big", ""))
    fb = _fit(d, big, int(spec.get("big_size", 66)), True, w - 92)
    d.text((44, 80), big, font=fb, fill=pal.ink)
    y = 80 + fb.size + 28
    for row in spec.get("rows") or []:
        d.text((44, y), row, font=font(30), fill=pal.dim)
        y += 46
    if spec.get("rule"):
        d.rectangle([44, y + 12, w - 80, y + 18], fill=pal.gold[:3] + (180,))
        y += 30
    if spec.get("footnote"):
        d.text((44, y + 8), spec["footnote"], font=font(26), fill=pal.gold)
    return img


def _card_table(spec: dict, pal: Palette) -> Image.Image:
    w = int(spec.get("w", 1180))
    cols = spec.get("columns") or [{"label": ""}]
    rows = spec.get("rows") or []
    row_h = int(spec.get("row_h", 64))
    head_h = int(spec.get("head_h", 56))
    pad = int(spec.get("pad", 46))
    foot_h = 78 if spec.get("footnote") else 14
    h = int(spec.get("h", 104 + head_h + row_h * len(rows) + foot_h))
    img, d = _panel(w, h, pal, spec.get("alpha", 192))
    _spaced(d, (pad, 26), spec.get("title", ""), font(26, True), pal.gold, 1.2)

    span = w - pad * 2
    ratios = [float(c.get("w", 1)) or 1 for c in cols]
    total = sum(ratios)
    cw = [int(span * r / total) for r in ratios]
    xs, x = [], pad
    for c in cw:
        xs.append(x)
        x += c

    top = 92

    def _ax(ci, align):
        if align == "r":
            return xs[ci] + cw[ci] - 8
        if align == "m":
            return xs[ci] + cw[ci] // 2
        return xs[ci]

    for ci, c in enumerate(cols):
        al = c.get("align", "l")
        d.text((_ax(ci, al), top), str(c.get("label", "")), font=font(24, True),
               fill=pal.grey, anchor={"l": "la", "r": "ra", "m": "ma"}[al])
    d.line([(pad, top + head_h - 16), (w - pad, top + head_h - 16)], fill=pal.grey[:3] + (200,), width=2)

    y = top + head_h
    hi = set(spec.get("highlight") or [])
    accent = int(spec.get("accent_col", 0))
    base_size = int(spec.get("size", 30))
    for ri, row in enumerate(rows):
        if ri in hi:
            d.rectangle([pad - 16, y - 4, w - pad, y + row_h - 10], fill=pal.gold[:3] + (26,))
            d.rectangle([pad - 16, y - 4, pad - 10, y + row_h - 10], fill=pal.gold[:3] + (205,))
        for ci in range(min(len(row), len(cols))):
            al = cols[ci].get("align", "l")
            f = _fit(d, str(row[ci]), base_size, ci == 0, cw[ci] - 22)
            fill = pal.gold if (ri in hi and ci == accent) else pal.ink
            d.text((_ax(ci, al), y + 10), str(row[ci]), font=f, fill=fill,
                   anchor={"l": "la", "r": "ra", "m": "ma"}[al])
        y += row_h

    if spec.get("footnote"):
        d.text((pad, h - 46), spec["footnote"], font=font(24), fill=pal.dim)
    return img


CARD_TYPES = {
    "stat": _card_stat,
    "bars": _card_bars,
    "columns": _card_columns,
    "lines": _card_lines,
    "table": _card_table,
}


# ---------------------------------------------------------------- episode assets


def corner_bug(ep: Episode, pal: Palette) -> str:
    frame = Image.new("RGBA", (ep.width, ep.height), (0, 0, 0, 0))
    d = ImageDraw.Draw(frame)
    line1 = (ep.branding or {}).get("line1", "REAL CHINA")
    line2 = (ep.branding or {}).get("line2", "")
    d.text((96, 58), line1, font=font(30, True), fill=pal.ink[:3] + (205,))
    if line2:
        d.text((96, 100), line2, font=font(26), fill=pal.gold[:3] + (200,))
        d.rectangle([96, 150, 96 + int(d.textlength(line2, font=font(26)) * 1.1), 153], fill=pal.gold[:3] + (190,))
    out = os.path.join(ep.build, "frame.png")
    frame.save(out)
    return out


def endcard_rows(ep: Episode):
    """Three stacked lines for the closing card: name, subtitle, series."""
    b = ep.branding or {}
    pal = Palette(b)
    texts = b.get("endcard") or [b.get("line1", "REAL CHINA"), b.get("line3", ""), b.get("line2", "")]
    sizes = [104, 40, 30]
    bold = [True, False, False]
    fills = [(238, 235, 228), (168, 165, 158), pal.gold[:3]]
    ys = [400, 560, 650]
    return [(t, y, font(s, bd), f) for t, y, s, bd, f in zip(texts, ys, sizes, bold, fills) if t]


def end_card(ep: Episode, pal: Palette) -> str:
    img = Image.new("RGB", (ep.width, ep.height), (9, 10, 11))
    d = ImageDraw.Draw(img)
    for text, y, f, fill in endcard_rows(ep):
        w = d.textlength(text, font=f)
        d.text(((ep.width - w) / 2, y), text, font=f, fill=fill)
    out = os.path.join(ep.build, "endcard.png")
    img.save(out)
    return out


def build_cards(ep: Episode, spec: Sequence[dict] = ()) -> List[str]:
    """Draw every card declared in the manifest (or in `spec`). Returns the paths."""
    os.makedirs(ep.build, exist_ok=True)
    pal = Palette(ep.branding)
    written = []

    for item in spec:
        kind = item.get("type", "stat")
        if kind not in CARD_TYPES:
            raise ValueError(f"unknown card type '{kind}' (known: {', '.join(CARD_TYPES)})")
        img = CARD_TYPES[kind](item, pal)
        out = os.path.join(ep.build, item["name"])
        img.save(out)
        written.append(out)

    written.append(corner_bug(ep, pal))
    written.append(end_card(ep, pal))
    return written


def build_assets(ep: Episode) -> List[str]:
    """Read `cards:` from the manifest and also build corner + end card."""
    import yaml

    with open(ep.path, "r", encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    return build_cards(ep, raw.get("cards") or [])


# ---------------------------------------------------------------- cover


def cover(ep: Episode) -> str:
    spec = ep.cover or {}
    if not spec:
        raise ValueError("no `cover:` block in the manifest")
    src_alias = spec.get("source")
    if not src_alias:
        raise ValueError("cover.source is required")
    src_path = ep.source_path(src_alias)
    ss = float(spec.get("ss", 0))
    frame_png = os.path.join(ep.build, "cover_frame.png")
    os.makedirs(ep.build, exist_ok=True)
    args = ["-ss", str(ss), "-i", src_path]
    clean = (ep.custom_vf or {}).get(src_alias)
    if clean:
        # Same clean-up the cut applies: burned-in captions and channel handles
        # must not reappear on the thumbnail.
        args += ["-vf", clean]
    args += ["-frames:v", "1", frame_png]
    ff.run(args, label="cover frame")

    w, h = int(spec.get("width", 1280)), int(spec.get("height", 720))
    im = Image.open(frame_png).convert("RGB").resize((w, h), Image.LANCZOS)
    im = ImageEnhance.Contrast(im).enhance(float(spec.get("contrast", 1.08)))
    im = ImageEnhance.Color(im).enhance(float(spec.get("saturation", 1.05)))

    shade = int(spec.get("shade_width", int(w * 0.64)))
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    for x in range(min(shade, w)):
        md.line([(x, 0), (x, h)], fill=int(246 * (1 - x / float(shade)) ** 1.05))
    im = Image.composite(Image.new("RGB", (w, h), tuple(spec.get("shade_color", (6, 7, 8)))), im, mask)

    pal = Palette(ep.branding)
    d = ImageDraw.Draw(im)
    big = str(spec.get("big", ""))
    fb = _fit(d, big, int(spec.get("big_size", int(h * 0.24))), True, int(w * 0.62))
    d.text((66, 52), big, font=fb, fill=pal.ink[:3])
    y = 52 + fb.size + 24
    kicker = spec.get("kicker", "")
    if kicker:
        d.text((70, y), kicker, font=font(int(h * 0.07), True), fill=pal.gold[:3])
        y += int(h * 0.07) + 26
    d.line([(70, y), (70 + int(w * 0.38), y)], fill=pal.gold[:3], width=3)
    y += 28
    for key, size in (("sub1", int(h * 0.038)), ("sub2", int(h * 0.058))):
        if spec.get(key):
            d.text((70, y), spec[key], font=font(size, key == "sub2"), fill=(216, 212, 204) if key == "sub1" else pal.ink[:3])
            y += size + 18
    footer = spec.get("footer") or "  ·  ".join(x for x in ((ep.branding or {}).get("line1"), (ep.branding or {}).get("line2")) if x)
    if footer:
        d.text((70, h - int(h * 0.13)), footer, font=font(int(h * 0.032), True), fill=pal.gold[:3])

    out = os.path.join(ep.base, spec.get("output", f"cover_{w}x{h}.png"))
    im.save(out, quality=96)
    return out


# ---------------------------------------------------------------- shorts overlay


def shorts_overlay(
    ep: Episode,
    size: Tuple[int, int],
    square_y: int,
    kickers: Sequence[str],
    title: Sequence[str],
    big: str,
    caption: str,
    out_path: str,
) -> str:
    """Transparent card layer for a vertical cut: kicker + 2-line title on top, big number + caption below the square."""
    w, h = size
    pal = Palette(ep.branding)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    y = int(h * 0.062)
    for k in kickers:
        if k:
            _spaced(d, (w / 2, y), k, font(24, True), pal.gold, 6, "ma")
            y += 44
    for line in title:
        d.text((w / 2, y), line, font=font(62, True), fill=pal.ink[:3] + (255,), anchor="ma")
        y += 78
    d.line([(w / 2 - 46, y + 6), (w / 2 + 46, y + 6)], fill=pal.gold[:3], width=3)

    fy = square_y + int((h - square_y) * 0.60)
    fb = _fit(d, big, 148, True, int(w * 0.9))
    d.text((w / 2, fy - 80), big, font=fb, fill=pal.gold[:3], anchor="ma")
    _spaced(d, (w / 2, fy + 90), caption, font(30), pal.ink[:3] + (235,), 2.2, "ma")

    im.save(out_path)
    return out_path
