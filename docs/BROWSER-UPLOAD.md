# Uploading, without handing your password to a script

**English** · [中文](BROWSER-UPLOAD.zh-CN.md)

This repo stops at a sheet of text. That is on purpose: upload automation rots
faster than any other part of a pipeline, and the failure mode — a half-filled
form, a video left private by accident — is expensive.

Two workable patterns:

**Manual.** `ccp publish` gives you the title, description, chapters, tags and
credits in one file, plus a JSON if you would rather paste fields individually.
Fifteen minutes per video, zero maintenance.

**Semi-automatic.** Drive your own already-logged-in browser session, using the
publish JSON as the input for the form. If you go this route, these are the
things that actually break:

- **Session upload quotas.** A browser automation layer may cap a single upload
  around 64 MiB per session, well under a three-minute 1080p master. Serving the
  file from `http://127.0.0.1:<port>` and constructing a `File` from a fetched
  `Blob` is the usual way around it — the file never touches the file input.
- **The file input is not always ready.** Clicking a "select file" button
  immediately after the dialog opens can race the DOM. Setting the input's
  `files` and dispatching `change` is more reliable than clicking.
- **Hashtags open a popover.** Typing a title that contains `#Shorts` can pop a
  suggestion layer that swallows the next keystrokes. Dismiss it before typing
  the description.
- **The "made for kids" question blocks submission.** It is a required radio and
  the publish button stays disabled until it is answered. Same for the audience
  section if your account has it.
- **Visibility is three states, not two.** Public / unlisted / private. Public is
  a deliberate choice; a failed flow leaves the video private, which looks
  identical to "uploaded" in a listing.
- **There is a review gate.** Right after you publish, the site may say it is
  still checking the content and suggest keeping it private. Publishing anyway is
  allowed; understanding that you chose to is the point.

Whatever you automate, verify the result by reading the video's own page
afterwards: title, visibility, thumbnail, and the "related video" link if you use
one. A form that looked filled is not evidence that it saved.
