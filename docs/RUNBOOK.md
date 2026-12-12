# Runbook — one episode, start to finish

**English** · [中文](RUNBOOK.zh-CN.md)

The order below is the order the code expects, not a suggestion. Each step leaves
behind something the next step reads.

## 0. Set up

```bash
python -m ccp.cli doctor
```

You want three `[ok]` lines and no `[x]`.

## 1. Write the manifest

Copy `examples/ep-demo.yaml` next to your footage and fill in:

- `sources` — one entry per file, with `author` and `license` filled in as you go.
  Doing it now is cheaper than reconstructing it from browser history later.
- `edl` — the shot list. This is the only place timing lives for picture.
- `lines` — the script, one spoken paragraph per entry, with a `start` mark.
- `cards` — the numbers you want on screen, with the numbers in them.

## 2. Get and inspect the footage

```bash
python -m ccp.cli download ep.yaml
python -m ccp.cli inspect  ep.yaml
```

`inspect` prints size, fps, duration, whether there is audio, and the `crop=` that
`cropdetect` suggests. It also writes `chk/sheet_<name>.jpg`, a 12-frame contact
sheet — open those before you cut. This is where you catch:

- burned-in captions you will have to crop out of frame;
- letterbox bars;
- shots that look fine as a still and are dead on screen (a slow pan of nothing);
- a source shorter than the `ss + dur` you planned.

## 3. Draw the stills

```bash
python -m ccp.cli assets ep.yaml
```

Writes `build/frame.png` (corner bug), one PNG per card, and `build/endcard.png`.
Re-run it every time you change a number in a card — it costs a second.

## 4. Voice

If your wavs exist, nothing to do. If you have URLs:

```bash
python -m ccp.cli voice ep.yaml --tempo 1.25
```

This fetches, resamples, measures, and writes `vo/durs.json`. It also warns when
the narration is longer than the cut, or when the last line ends far before the
picture does — both are usually a sign the edit list needs another shot, not that
the tempo needs pushing further.

## 5. Build

```bash
python -m ccp.cli build ep.yaml
```

Four things happen in order: segments, concat, VO mix, final. While iterating,
build only what changed:

```bash
python -m ccp.cli build ep.yaml --stages segments     # after editing the edl
python -m ccp.cli build ep.yaml --stages final        # after editing captions only
```

`--dry-run` prints the ffmpeg command for each piece. When something looks wrong,
that command is the fastest way to find out why.

## 6. Stills and the vertical cut

```bash
python -m ccp.cli cover ep.yaml
python -m ccp.cli short ep.yaml
```

The cover is a frame from your own cut with a left-side vignette and type. Change
`cover.ss` until the frame is the one you want — it is one number, and re-running
takes a second.

## 7. The upload sheet

```bash
python -m ccp.cli publish ep.yaml
```

Writes `<slug>_publish.md` (for you) and `<slug>_publish.json` (for whatever you
paste into a form). If any source has no licence, the sheet says so at the top.

## Pitfalls that cost real time

**Crop before scale.** A `crop=` that removes a caption band must run before the
generic `scale=-2:1080`, otherwise you scale the letterbox into the picture and
crop a second time in the wrong place.

**`cropdetect` talks on stderr.** It writes `crop=W:H:X:Y` lines into the log, not
stdout. `ccp.ff.detect_crop` greps stderr and takes the last hit for that reason.

**A segment longer than its source freezes.** `ss + dur` past the end of the file
gives you a still frame or a failed encode. `build` warns when it sees it; take
the warning seriously.

**Sources without audio need a silent track.** Otherwise the segment encode has no
audio stream to map and the concat produces a video with gaps in the mix.

**The `subtitles` filter resolves paths relative to the process cwd.** `build_final`
runs ffmpeg with `cwd=build/` so a plain SRT filename works everywhere; do not
"improve" it into an absolute Windows path, the `:` in `C:\` breaks the filter
argument.

**Re-encode at concat.** Copying packets between segments that came from slightly
different sources is faster and produces timestamp drift. The concat step
re-encodes for that reason.

**Captions are timed by characters, not by words.** It is crude and it works: a
line spoken in 10.5s with three sentences gets each sentence a share proportional
to its length. If a caption runs long, shorten the sentence, not the `max_chars`.
