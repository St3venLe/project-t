# Codex Project Instructions

This repo also contains Claude-style skills and subagent role prompts under
`.claude/`. Codex does not automatically read `.claude/agents/*.md` as callable
agents, so use the bridge below.

## Project Skills

The project skills live in `.claude/skills/*/SKILL.md`. They are intentionally
project-local and must not be installed or symlinked into global Codex skill
directories such as `~/.codex/skills/`:

- `video-pipeline-orchestrator`
- `python-pipeline-engineering`
- `ffmpeg-rendering`
- `highlight-selection-tuning`
- `pipeline-qa`

When a task matches one of those skill descriptions, read the corresponding
`.claude/skills/<name>/SKILL.md` manually before working. Treat the loaded file
as a project-local skill for this repo only.

## Claude Agent Role Prompts

Claude subagents live in `.claude/agents/*.md`. Codex cannot register those as
named subagents directly. When the user explicitly asks to use subagents,
delegation, or parallel agent work, use Codex's subagent tool and pass the
matching `.claude/agents/*.md` file content as the role/task prompt.

Role mapping:

- `pipeline-planner.md`: use for stage-scoped planning.
- `python-engineer.md`: use for backend/app Python, config, storage, API, models.
- `media-render-specialist.md`: use for FFmpeg, rendering, captions, layout.
- `selection-quality-tuner.md`: use for candidates, ranking, prompts, media scoring.
- `qa-verifier.md`: use for verification, tests, stage-boundary checks.

Do not spawn Codex subagents just because a role file exists. Spawn them only
when the user explicitly requests subagents/delegation/parallel agent work, or
when the active system instructions explicitly allow it.

## Reliability Contract

This pipeline should degrade gracefully. External failures such as invalid
OpenAI keys, quota exhaustion, yt-dlp failures, or FFmpeg builds missing
`subtitles` support should produce clear diagnostics and reduced output when
possible, not silent crashes.
