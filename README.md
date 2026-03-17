# xiaoman-openclaw-skills

Public bundle of reusable OpenClaw skills extracted from a working local setup and cleaned for sharing.

This repository is meant to help other OpenClaw or Codex users quickly copy, review, and install useful workspace-scoped skills without importing private workspace state.

## Included Skills

| Skill | What it does | Extra requirements |
| --- | --- | --- |
| `memory-lancedb-pro-skill` | Guidance for installing and configuring the `memory-lancedb-pro` memory plugin | Requires the underlying `memory-lancedb-pro` plugin and provider keys depending on plan |
| `multi-search-engine` | Search workflow covering multiple domestic and global search engines | No API key required |
| `openai-whisper` | Local Whisper CLI transcription guidance | Requires `whisper` CLI |
| `skill-creator` | Create, adapt, test, and improve OpenClaw/Codex skills | Python recommended for bundled scripts |
| `summarize` | Summarize URLs and files with the `summarize` CLI | Requires `summarize` CLI and provider API key |
| `tavily-search` | Tavily-based AI web search | Requires Node.js and `TAVILY_API_KEY` |
| `transcribe` | OpenAI transcription and diarization workflow | Requires Python 3, `openai` package, and `OPENAI_API_KEY` |
| `video-frames` | Extract frames from video with `ffmpeg` | Requires `ffmpeg` |

## What Is Included

- Public-safe skill folders under the repository root
- Bundled scripts, references, and assets needed by those skills
- A sample env file for `tavily-search`

## What Is Not Included

This repository intentionally excludes local or sensitive workspace data such as:

- `SOUL.md`, `USER.md`, `MEMORY.md`
- device pairings, credentials, tokens, and chat bindings
- live `.env` secrets
- personal contact assets from the source workspace
- the full `openclaw.json` from the source machine

## Quick Start

1. Clone this repo:

```bash
git clone git@github.com:M1Albert/xiaoman-openclaw-skills.git
```

2. Copy one or more skill folders into your OpenClaw workspace skills directory:

```text
<openclaw-workspace>/skills/
```

Example:

```text
workspace/
  skills/
    transcribe/
    tavily-search/
    video-frames/
```

3. Install the dependencies required by the skills you want to use.

4. Set the environment variables required by those skills.

5. Restart OpenClaw if your runtime caches available skills.

## Install and Configure

Detailed setup instructions, dependency notes, and Windows/macOS/Linux examples are in [INSTALL.md](./INSTALL.md).

## Recommended Minimal Setup

If you want the smallest useful starter set:

- `multi-search-engine`
- `video-frames`
- `transcribe`
- `tavily-search`

That combination covers search, video inspection, and audio transcription with relatively little overlap.

## Compatibility Notes

- These skills were originally used in a macOS OpenClaw workspace.
- Most skills are portable as-is because they are documentation-first.
- `video-frames/scripts/frame.sh` is a Bash wrapper around `ffmpeg`; Windows users may want a PowerShell wrapper or to call `ffmpeg` directly.
- `transcribe` is cross-platform as long as Python and the `openai` package are available.

## Attribution

Some skills include upstream attribution or bundled licenses. Keep those files when copying or redistributing:

- `skill-creator` includes an Apache 2.0 license and adapted origin note
- `transcribe` includes an Apache 2.0 license
- `memory-lancedb-pro-skill` references upstream `CortexReach` resources

## Security Notes

- Do not commit real `.env` files.
- Prefer environment variables in your shell, service manager, or OpenClaw runtime.
- Review each skill before installing it into a production workspace.
