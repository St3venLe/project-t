# Viet Short Maker

Vietnamese-only long-form video to short-form clip pipeline.

This project is intentionally local-first. The first milestone is quality:

```text
YouTube URL or local video
-> Vietnamese transcription
-> Vietnamese highlight selection
-> 9:16 video render
-> Vietnamese captions
```

## Quick Start

```bash
cd "/Users/stevenle/Documents/Self studying/Project T/viet-short-maker"
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Add your OpenAI key to `.env`, then run:

```bash
python run_pipeline.py "https://www.youtube.com/watch?v=VIDEO_ID" --clips 3
```

Check your setup:

```bash
.venv/bin/python check_setup.py
```

To test a freshly copied key without saving it:

```bash
.venv/bin/python debug_openai_key.py
```

For a local video:

```bash
python run_pipeline.py "/absolute/path/to/video.mp4" --clips 3
```

Outputs are written to:

```text
data/outputs/<job_id>/
  source.mp4
  audio.mp3
  transcript.json
  candidates.json
  highlights.json
  clips/
```

## Common First Error

If you see:

```text
429 insufficient_quota
```

the pipeline reached the transcription step, but OpenAI rejected the request
because the API key/project has no available quota. Add billing/credits, use a
different key, or switch to local transcription.

If highlight ranking reports an OpenAI authentication failure, the pipeline will
continue with heuristic ranking. Run the setup checker to verify the key,
organization, and project IDs:

```bash
.venv/bin/python check_setup.py
```

For local transcription:

```bash
.venv/bin/pip install faster-whisper
```

Then edit `.env`:

```env
ASR_PROVIDER=local
ASR_MODEL=large-v3
```

The transcriber is primed with an ASR prompt for names, channel terms, and
repeated phrases. By default the pipeline **auto-derives this prompt per video**:
it transcribes a short sample, asks the model what the movie is about
(characters, setting, channel), and uses that for the full pass — so you are no
longer locked to one show. `ASR_PROMPT` is just the generic fallback base.

```env
ASR_PROMPT=Phim truyền hình Việt Nam, đối thoại gia đình, cảm xúc, mâu thuẫn, tranh cãi.
ASR_PROMPT_AUTO=true   # set false to use ASR_PROMPT verbatim with no per-video step
ASR_SAMPLE_SECONDS=240 # length of the cheap sample pass used to learn context
```

If burned captions are missing, check whether your FFmpeg build includes ASS
subtitle support:

```bash
ffmpeg -filters | grep subtitles
```

The default Homebrew `ffmpeg` formula omits the `subtitles`/`libass` and
`drawtext` filters. For the best output, point `FFMPEG_BIN`/`FFPROBE_BIN` at a
full build (Homebrew `ffmpeg-full` includes libass, drawtext, and gblur):

```env
FFMPEG_BIN=/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg
FFPROBE_BIN=/opt/homebrew/opt/ffmpeg-full/bin/ffprobe
```

With libass present, captions render as native ASS (crisp diacritics). Without
it, the app falls back to a PNG caption overlay, then to no captions — it never
fails the clip.

## Short-Form Layout

The default render is an immersive, native short-form look: the video fills the
9:16 frame over a blurred, zoomed copy of itself (no flat bars, all footage
kept), with a bold headline on a soft top gradient and large captions in the
lower third. Drama keywords are highlighted in the accent color, and captions
show as short punchy chunks to hold attention.

Tune the look in `.env`:

```env
RENDER_LAYOUT=blur_fill      # blur_fill | crop | bars
RENDER_BLUR_SIGMA=24         # background blur strength
RENDER_SHOW_BRAND=false      # set true to draw the channel logo/badge
RENDER_CAPTION_FONTSIZE=84   # caption size
RENDER_ACCENT_COLOR=#D7F05F  # headline underline + caption keyword highlight
```

## Improving Selection Quality

The ranker now uses both the script and lightweight media signals. Before the
LLM chooses clips, the pipeline scans candidate windows for audio spikes,
silence/volume contrast, motion, hard visual changes, and optionally OpenAI
vision on sampled frames. This helps it catch trigger moments that are obvious
in the video but weak in the transcript.

Tune this in `.env`:

```env
MULTIMODAL_SCORING=true
MULTIMODAL_CANDIDATE_LIMIT=12
VISION_SCORER=openai
VISION_MODEL=gpt-4.1-mini
VISION_CANDIDATE_LIMIT=6
VISION_FRAMES_PER_CANDIDATE=4
```

`VISION_SCORER=openai` sends frame samples from only the top candidates to a
vision model, so it costs more and runs slower but can identify face-offs,
pointing, crowd reactions, physical fights, and close-up reactions. Set
`VISION_SCORER=local` to keep the media analysis fully local while still using
audio and frame-change signals.

The selection prompt prioritizes arguments, fights, threats, betrayal, being
kicked out, fear, and direct confrontation. For real model improvement, collect
examples after every run:

```jsonl
{"transcript":"...", "candidate_id":"c001", "label":"good", "reason":"argument starts immediately"}
{"transcript":"...", "candidate_id":"c002", "label":"bad", "reason":"too calm / no payoff"}
```

After you have a few hundred labeled candidates, use them to fine-tune or
evaluate a ranking model. Do not fine-tune first; label what “clickable but
truthful” means for your videos, then train against that.

## Learning Across Videos

The pipeline keeps a small knowledge store under `KNOWLEDGE_DIR` (default
`data/knowledge/`) that compounds over time:

- **Per-series** (`series/<key>.json`): recurring characters, setting, and
  vocabulary for one channel/show. A new episode of a known series is primed from
  this instantly, before its sample pass even runs.
- **Global** (`global.json`): a Vietnamese-drama lexicon plus learned good/bad
  phrases and signal weights from your feedback.

Unsupervised accumulation runs automatically after every job. To teach it which
clips actually worked, feed back manual labels and/or real engagement numbers:

```bash
python learn_from_feedback.py --labels labels.jsonl --engagement engagement.json
```

- `labels.jsonl`: `{"job_id":"job_...","candidate_id":"c001","label":"good"}`
  (or supply `"text"` inline instead of `job_id`/`candidate_id`).
- `engagement.json`: list of `{"job_id","candidate_id","views","watch_through"}`;
  top performers become positive examples, bottom performers negative.

A phrase is only promoted above `LEARNING_MIN_SUPPORT` distinct supporting clips,
so one-off examples never overfit selection. Learned phrases apply a **bounded**
nudge on top of the base heuristics — delete `data/knowledge/` to reset to a
clean first run. Set `LEARNING_ENABLED=false` to turn the whole loop off.

Good labels should include both transcript and video observations:

```jsonl
{"candidate_id":"c014","label":"good","reason":"woman points and shouts before the family reacts"}
{"candidate_id":"c022","label":"bad","reason":"line sounds dramatic, but the scene is static and slow"}
```

## Development Path

1. Make the CLI pipeline reliable on 5-10 Vietnamese videos.
2. Improve clip selection using your manual labels.
3. Improve caption style and crop quality.
4. Add the web UI when the pipeline consistently produces usable shorts.

## API Server

The FastAPI starter is available:

```bash
.venv/bin/uvicorn backend.app.main:app --reload
```

Open:

```text
http://127.0.0.1:8000
```

API docs:

```text
http://127.0.0.1:8000/docs
```
