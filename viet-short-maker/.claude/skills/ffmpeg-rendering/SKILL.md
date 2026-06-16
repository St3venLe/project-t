---
name: ffmpeg-rendering
description: How to render 9:16 short clips with burned Vietnamese captions in viet-short-maker — FFmpeg/ffprobe invocation, the libass/subtitles capability check and ASS→PNG→no-caption fallback chain, the drama-style brand layout, and diacritic-safe text. Use for any clip rendering, caption, FFmpeg filter, or video layout work.
---

# FFmpeg Rendering

How to turn a chosen highlight into a finished 9:16 `.mp4` with captions, without
the render silently breaking across different FFmpeg builds. Owns
`rendering/clipper.py` and `rendering/captions.py`.

## The FFmpeg capability problem (read this first)
FFmpeg builds vary, and the missing `subtitles`/`libass` filter is this project's
biggest source of silent breakage. Homebrew's default `ffmpeg` formula commonly
**omits** it. Rules:
- **Detect, don't assume.** Check for the filter (`ffmpeg -filters | grep
  subtitles`) before relying on ASS rendering.
- **Honor `FFMPEG_BIN` / `FFPROBE_BIN`** from `Settings` — users point these at
  custom builds like `ffmpeg-full`. Never hardcode `ffmpeg`/`ffprobe`.

## The caption fallback chain (never hard-fail)
Captions degrade in tiers, matching the pipeline-wide reliability rule:
1. **Native ASS** captions via libass (best quality).
2. **PNG overlay** — pre-render caption text to an image and overlay it.
3. **No captions** — render the clip without captions rather than failing.
A missing filter lowers caption quality; it must never fail the clip. Always
report which tier actually fired.

## The 9:16 layout contract
The default render **preserves horizontal footage** inside the 9:16 canvas (no
crop): drama-style top title area, central video stage, brand logo badge top-right,
subtitles in the lower bar. Tunables come from `Settings`/`.env`: `BRAND_NAME`,
`BRAND_LOGO_PATH`, `RENDER_BAR_COLOR`, `RENDER_ACCENT_COLOR`. New layout knobs
thread through `Settings` and `.env.example`.

## Command construction rules
- **Build commands as argument lists, never shell strings.** The project path
  contains a space and captions contain Vietnamese diacritics — string commands
  break on both. Pass args as a list to subprocess.
- **Probe first.** Use ffprobe to read source dimensions and duration before
  building filters; don't assume 16:9 input.
- **Diacritics are the point.** Use a font and encoding that render full
  Vietnamese diacritics; mojibake captions are a failed render. ASS/subtitle files
  must be UTF-8.
- **Log the exact command** (the arg list) when a render fails, so the failure is
  diagnosable.

## Verify
Render one real test clip and confirm the output file exists and is non-trivial in
size. When captions are involved, confirm and report which fallback tier fired —
don't claim ASS captions if libass was absent. To test the degradation path,
verify behavior with a libass-less ffmpeg.
