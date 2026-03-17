# xiaoman-openclaw-skills

Reusable OpenClaw skills collected from a working local setup and cleaned for public sharing.

## Included Skills

- `memory-lancedb-pro-skill`
- `multi-search-engine`
- `openai-whisper`
- `skill-creator`
- `summarize`
- `tavily-search`
- `transcribe`
- `video-frames`

## Install

Copy one or more skill directories into your OpenClaw workspace:

```text
<openclaw-workspace>/skills/
```

Example layout:

```text
workspace/
  skills/
    transcribe/
    video-frames/
    tavily-search/
```

## Dependencies

- `tavily-search`: Node.js and `TAVILY_API_KEY`
- `transcribe`: Python 3, `openai` package, and `OPENAI_API_KEY`
- `video-frames`: `ffmpeg`
- `openai-whisper`: Whisper CLI
- `summarize`: summarize CLI plus a provider API key

## Notes

- This repo intentionally excludes personal workspace files such as `SOUL.md`, `USER.md`, `MEMORY.md`, device credentials, and live `.env` secrets.
- `tavily-search/.env.example` is included as a template. Create your own local `.env` if you want to use it outside OpenClaw-managed env vars.
- Some skills are adapted from upstream/open-source work. Keep existing license and attribution files when redistributing.
