---
name: highlight-selection-tuning
description: How to improve which moments viet-short-maker picks as shorts — tuning the Vietnamese drama ranking prompt, candidate generation, multimodal/vision media-signal scoring, the heuristic fallback, and label-based evaluation. Use for clip-selection quality, prompt edits, ranking changes, vision/media scoring, or eval/label work.
---

# Highlight Selection Tuning

How to make the pipeline pick *clickable but truthful* Vietnamese drama moments.
Owns `highlights/prompts.py`, `llm_ranker.py`, `candidate_generator.py`,
`signal_analyzer.py`, and `evaluation/metrics.py`.

## What a good pick is
The selection target is Vietnamese drama trigger moments: **arguments, fights,
threats, betrayal, being kicked out, fear, direct confrontation.** The failure
mode to avoid: a line that *sounds* dramatic over a static, slow scene. A good
pick is dramatic in **both** the words and the picture.

## Selection fuses two signals — tune the fusion
1. **Transcript signal** — `llm_ranker.py` + the prompt in `prompts.py` reading the
   Vietnamese script.
2. **Media signal** — `signal_analyzer.py` scans candidate windows for audio
   spikes, silence/volume contrast, motion, hard visual changes, and (optionally)
   OpenAI vision on sampled frames. This catches on-screen drama that's weak in
   text (pointing, crowd reactions, physical fights, close-up reactions).

When changing one, ask whether the *combined* pick improved — not just one signal
in isolation.

## Rules that must hold
- **Generalize, don't overfit.** Encode the *principle* of a trigger moment so the
  ranker handles unseen videos. Patching one example is forbidden.
- **Keep the heuristic fallback.** `rank_highlights` must still rank without the
  LLM when OpenAI auth/quota fails. Improving the LLM path must not delete the
  non-LLM path.
- **Preserve vision cost-gating.** `VISION_SCORER=openai` sends frames from only
  the top candidates (`VISION_CANDIDATE_LIMIT`, `VISION_FRAMES_PER_CANDIDATE`)
  because it costs money/time. Don't make vision scan every candidate.
  `VISION_SCORER=local` must keep media analysis fully local.
- **Vietnamese-first.** Prompts and heuristics operate on Vietnamese text, names,
  channel terms (e.g. THVL), and diacritics. Never assume English tokenization.
- **Output shape.** Ranked highlights expose `.to_dict()` and are written to
  `highlights.json`, then read by the renderer. Coordinate shape changes downstream.

## Evaluation — how you know it helped
Collect labels in the README's JSONL format and score with
`evaluation/metrics.py`. A good label cites **both** transcript and video
observation:
```jsonl
{"candidate_id":"c014","label":"good","reason":"woman points and shouts before the family reacts"}
{"candidate_id":"c022","label":"bad","reason":"line sounds dramatic, but the scene is static and slow"}
```
Label what "clickable but truthful" means *before* training anything — do not
fine-tune first.

## Verify
Re-run the ranker on a saved `candidates.json` from a prior job; inspect chosen
highlights and their reasons. If labels exist, report the metric delta. Never call
a prompt "better" without comparing actual picks.
