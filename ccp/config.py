"""Episode manifest model.

One episode = one YAML file. Everything numeric lives there, so re-cutting an
episode is an edit, not a code change.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import yaml

DEFAULT_GRADE = "eq=contrast=1.05:brightness=-0.008:saturation=0.95"
SUBTITLE_STYLE = (
    "FontName={font},FontSize={size},PrimaryColour=&H00F0EDE6,"
    "OutlineColour=&H64000000,BackColour=&H64000000,"
    "BorderStyle=1,Outline=1.8,Shadow=0.8,MarginV={margin_v},Alignment=2"
)


@dataclass
class Source:
    alias: str
    url: str = ""
    file: str = ""
    author: str = ""
    license: str = ""
    note: str = ""

    def path(self, base: str) -> str:
        return os.path.join(base, self.file) if self.file else ""


@dataclass
class Segment:
    src: str
    ss: float
    dur: float
    card: Optional[str] = None
    card_at: Tuple[int, int] = (0, 0)
    card_delay: float = 0.6
    card_tail: float = 0.6
    note: str = ""


@dataclass
class Line:
    id: str
    start: float
    text: str
    vo: str = ""
    url: str = ""

    def vo_path(self, base: str) -> str:
        return os.path.join(base, self.vo) if self.vo else ""


@dataclass
class Episode:
    path: str
    base: str
    slug: str
    title: str
    width: int = 1920
    height: int = 1080
    fps: int = 25
    grade: str = DEFAULT_GRADE
    endcard_seconds: float = 4.0
    sources: Dict[str, Source] = field(default_factory=dict)
    custom_vf: Dict[str, str] = field(default_factory=dict)
    edl: List[Segment] = field(default_factory=list)
    lines: List[Line] = field(default_factory=list)
    branding: dict = field(default_factory=dict)
    subtitles: dict = field(default_factory=dict)
    cover: dict = field(default_factory=dict)
    shorts: dict = field(default_factory=dict)
    publish: dict = field(default_factory=dict)
    mix: dict = field(default_factory=dict)

    # ---------- derived ----------
    @property
    def build(self) -> str:
        return os.path.join(self.base, "build")

    @property
    def body_duration(self) -> float:
        return round(sum(s.dur for s in self.edl), 3)

    @property
    def total_duration(self) -> float:
        return round(self.body_duration + self.endcard_seconds, 3)

    def out_path(self, suffix: str) -> str:
        return os.path.join(self.base, f"{self.slug}_{suffix}.mp4")

    def source_path(self, alias: str) -> str:
        if alias not in self.sources:
            raise KeyError(f"unknown source alias '{alias}' (known: {', '.join(self.sources)})")
        path = self.sources[alias].path(self.base)
        if path and not os.path.exists(path):
            raise FileNotFoundError(
                f"source '{alias}' expected at {path}. Run `ccp download {self.path}` first, "
                f"or fix the `file:` field."
            )
        return path

    def subtitle_style(self) -> str:
        sub = self.subtitles or {}
        return SUBTITLE_STYLE.format(
            font=sub.get("font", "Georgia"),
            size=sub.get("size", 16),
            margin_v=sub.get("margin_v", 18),
        )

    def card_position(self, name: str) -> Tuple[int, int]:
        for seg in self.edl:
            if seg.card == name:
                return seg.card_at
        return (0, 0)

    # ---------- loading ----------
    @classmethod
    def load(cls, path: str) -> "Episode":
        path = os.path.abspath(path)
        with open(path, "r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}
        base = os.path.dirname(path)

        sources = {
            alias: Source(alias=alias, **(spec or {}))
            for alias, spec in (raw.get("sources") or {}).items()
        }
        edl = []
        for item in raw.get("edl") or []:
            edl.append(
                Segment(
                    src=item["src"],
                    ss=float(item.get("ss", 0)),
                    dur=float(item["dur"]),
                    card=item.get("card"),
                    card_at=tuple(item.get("card_at") or (0, 0)),
                    card_delay=float(item.get("card_delay", 0.6)),
                    card_tail=float(item.get("card_tail", 0.6)),
                    note=item.get("note", ""),
                )
            )
        lines = [
            Line(
                id=item["id"],
                start=float(item["start"]),
                text=item["text"].strip(),
                vo=item.get("vo", ""),
                url=item.get("url", ""),
            )
            for item in (raw.get("lines") or [])
        ]

        ep = cls(
            path=path,
            base=base,
            slug=raw.get("slug") or os.path.splitext(os.path.basename(path))[0],
            title=raw.get("title", ""),
            width=int(raw.get("width", 1920)),
            height=int(raw.get("height", 1080)),
            fps=int(raw.get("fps", 25)),
            grade=raw.get("grade", DEFAULT_GRADE),
            endcard_seconds=float(raw.get("endcard_seconds", 4.0)),
            sources=sources,
            custom_vf=raw.get("custom_vf") or {},
            edl=edl,
            lines=lines,
            branding=raw.get("branding") or {},
            subtitles=raw.get("subtitles") or {},
            cover=raw.get("cover") or {},
            shorts=raw.get("shorts") or {},
            publish=raw.get("publish") or {},
            mix=raw.get("mix") or {},
        )
        ep.validate()
        return ep

    def validate(self) -> None:
        if not self.edl:
            raise ValueError("edl is empty — nothing to cut")
        for seg in self.edl:
            if seg.src not in self.sources:
                raise ValueError(f"segment references unknown source '{seg.src}'")
            if seg.dur <= 0:
                raise ValueError(f"segment {seg.src}@{seg.ss} has non-positive duration")
        for line in self.lines:
            if line.start > self.total_duration:
                raise ValueError(f"line {line.id} starts at {line.start}s, past the {self.total_duration}s runtime")
        starts = [line.start for line in self.lines]
        if starts != sorted(starts):
            raise ValueError("lines must be in ascending start order")

    # ---------- compliance ----------
    def attribution(self) -> str:
        """Plain-text credit block for the video description."""
        rows = []
        for alias, src in self.sources.items():
            bits = [b for b in (src.author, src.license, src.url) if b]
            if bits:
                rows.append(f"- {alias}: " + " · ".join(bits))
        return "\n".join(rows) if rows else ""

    def unresolved_sources(self) -> List[str]:
        """Sources with no recorded author/licence — surface them, do not hide them."""
        return [a for a, s in self.sources.items() if not s.license]
