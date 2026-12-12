# china-clip-pipeline

**English** · [中文](README.zh-CN.md)

**Source footage in. Finished English episode out.**

A small, declarative toolchain for making English-narrated documentary shorts out
of Chinese-language footage — the kind of thing you build once you have made a
dozen episodes by hand and are tired of re-typing ffmpeg flags.

One episode is one YAML file. Everything else — cutting, grading, corner bug,
data cards, voice-over placement, burned-in captions, cover, vertical cut, upload
sheet — is derived from it.

```
  sources ──download──┐
                      ▼
              inspect / crop  ──  see what the footage actually is
                      ▼
         assets  ──  corner bug + data cards + end card + cover  (Pillow)
                      ▼
         build   ──  segments → concat → VO mix → loudnorm + SRT
                      ▼
         short   ──  1080x1920 card cut
                      ▼
         publish ──  title / description / chapters / credits sheet
```

## What it does, and what it deliberately does not

It does: fetch what you point it at, show you what that footage really is, cut it
to a timed edit decision list, place your narration, caption it, make the stills,
and hand you a review-ready upload sheet.

It does **not**: upload, log into an account, scrape feeds, or decide for you
whether you are allowed to republish the footage. Those are your calls. See
[docs/COMPLIANCE.md](docs/COMPLIANCE.md).

## Requirements

- Python 3.9+
- ffmpeg and ffprobe on `PATH`, or pointed at with `FFMPEG_BIN` / `FFPROBE_BIN`
- A serif font: Georgia is used if present (Windows/macOS ship it), otherwise it
  falls back to DejaVu Serif

```bash
pip install -r requirements.txt
python -m ccp.cli doctor      # tells you what is missing, if anything
```

## Quick start

```bash
cp examples/ep-demo.yaml my-episode.yaml     # edit: sources, edit list, script
python -m ccp.cli download my-episode.yaml   # pull sources into src/
python -m ccp.cli inspect  my-episode.yaml   # sizes, fps, duration, contact sheets
python -m ccp.cli assets   my-episode.yaml   # bug, cards, end card
python -m ccp.cli build    my-episode.yaml   # the episode
python -m ccp.cli cover    my-episode.yaml   # 1280x720 thumbnail
python -m ccp.cli short    my-episode.yaml   # 1080x1920 cut
python -m ccp.cli publish  my-episode.yaml   # upload sheet + json
```

Every stage is idempotent: finished segments are reused, so re-cutting one shot
costs one shot. `--force` re-renders; `--dry-run` prints the ffmpeg commands
instead of running them.

## The manifest

```yaml
sources:
  tap:    {file: src/tap.mp4,    author: "…", license: "permission"}
edl:                                       # shot list
  - {src: tap, ss: 100.0, dur: 2.0}
  - {src: tap, ss: 30.0,  dur: 4.0, card: card_bill.png, card_at: [1160, 600]}
lines:                                     # one spoken paragraph per entry
  - {id: S1, start: 2.0, text: "A tap. One tonne of water…", vo: vo/S1.wav}
```

`start` is the only timing decision you make for narration; the caption splitter
shares each line's spoken length out across its sentences, so captions stay in
sync without hand-written timecodes. `vo.url` lets `ccp voice` fetch each wav and
apply a tempo change (`--tempo 1.25`) before measuring it.

## Stage notes

**inspect** runs `cropdetect` and writes a 12-frame contact sheet per source, so
you can see burned-in captions, letterbox bars and dead shots before they end up
in the cut.

**segments** normalise every source to one size, one fps, one colour treatment,
then overlay the corner bug and an optional data card timed to the shot.

**final** is a single re-encode: mix the VO bed against the source audio at a low
bed level, `loudnorm` to −14 LUFS, and burn in the captions with libass.

**cover** is a frame from your own cut, a left-side vignette, and type. No episode
numbers in the artwork.

**short** keeps the picture square and centred and puts the type on the black
bands — not a crop of the 16:9 master, and not a blurred fill.

## Data cards

Four types, drawn from the manifest: `stat`, `bars`, `columns`, `lines`. They are
Pillow drawings, not screenshots, so the numbers live in version control next to
the script that quotes them.

## Repo layout

```
ccp/            the package (ff, config, media, voice, subtitle, timeline, cards, shorts, publish)
examples/       a complete manifest you can copy
docs/           runbook, compliance, browser-upload notes
```

## Contributing

Small, focused patches are welcome — a new card type, a crop helper, a caption
rule. Please keep the manifest as the source of truth: if a feature needs a
number, that number belongs in YAML, not in code.

## Licence

MIT. See [LICENSE](LICENSE).
