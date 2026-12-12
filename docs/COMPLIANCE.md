# Compliance

**English** · [中文](COMPLIANCE.zh-CN.md)

This toolchain moves footage from one place to another and makes a new film out of
it. That is the part that needs thinking about, not the ffmpeg.

Three separate questions, in this order:

**1. Do you have the right to use this footage at all?**
Owning a copy is not the same as being allowed to republish it. Downloading a
video from a platform does not grant a licence, and most platforms' terms forbid
it regardless of what copyright law would allow. If you did not shoot it, you
need one of: your own recording, a written permission, or a licence that actually
covers reuse (CC BY, CC0, stock licence, public domain).

**2. If you are quoting rather than reusing, is the quotation transformative?**
Commentary, criticism, news reporting, teaching and research are the classic
grounds for quotation in most jurisdictions. They are judged on purpose, amount,
and effect on the market — a thirty-second shot you analyse is different from
someone's whole film with new narration on top. Short excerpts, genuinely new
argument, and a credit are what make this defensible; the tool cannot make it
defensible for you.

**3. What do the platforms require?**
Your upload destination has its own rules about reused content, and so does the
source platform. Reused-content policies can affect monetisation even when a
video is allowed to stay up. Read the terms of both before you publish, not after
you get a strike.

## How the pipeline tries to keep you honest

- Every source in the manifest carries `author` and `license`. They are required
  fields in spirit: `ccp publish` prints a "Before you publish" block listing every
  source that has no licence recorded, and prints nothing if none are missing.
- `attribution()` in `ccp/config.py` builds the credit block that goes into the
  description. If you cannot fill it in, you probably should not publish the cut.
- Nothing in this repo uploads, authenticates, or scrapes. `download` is a
  yt-dlp wrapper you invoke explicitly, one URL at a time, from your own manifest.
- There is no batch "grab a channel" mode, and no attempt to evade platform
  detection. Those are not features that were left out by accident.

## About cleaning up a frame

`custom_vf` exists because real footage arrives with burned-in captions, channel
bugs, timecodes and letterbox bars. Cropping a caption band out of your own frame
is normal finishing work. Two uses are not acceptable and are not what this
feature is for:

- removing someone else's watermark so the source becomes harder to identify;
- shipping someone's footage unaltered with a credit as a substitute for
  permission.

If you have permission, clean the frame however you like and credit the source.
If you do not, the fix is to get permission — or to shoot it yourself. A camera
and an afternoon is usually cheaper than the alternative.
