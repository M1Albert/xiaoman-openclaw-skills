# Install xiaoman-openclaw-skills

This guide explains how to copy these skills into an OpenClaw workspace and configure the required dependencies.

## 1. Clone or Download

Clone with Git:

```bash
git clone git@github.com:M1Albert/xiaoman-openclaw-skills.git
```

Or download the repository ZIP from GitHub and extract it locally.

## 2. Find Your OpenClaw Workspace

In most setups, workspace-scoped skills live here:

```text
<openclaw-workspace>/skills/
```

If your OpenClaw config sets `agents.defaults.workspace`, use that path's `skills` subdirectory.

## 3. Copy the Skills

Copy the skill directories you want into your workspace.

Example target layout:

```text
workspace/
  skills/
    memory-lancedb-pro-skill/
    multi-search-engine/
    openai-whisper/
    skill-creator/
    summarize/
    tavily-search/
    transcribe/
    video-frames/
```

## 4. Install Dependencies

Only install what your selected skills need.

### `tavily-search`

- Requires Node.js
- Requires `TAVILY_API_KEY`

### `transcribe`

- Requires Python 3
- Requires the `openai` Python package
- Requires `OPENAI_API_KEY`

Suggested install:

```bash
python3 -m pip install openai
```

### `video-frames`

- Requires `ffmpeg`

### `openai-whisper`

- Requires the `whisper` CLI

### `summarize`

- Requires the `summarize` CLI
- Requires one provider key such as `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `XAI_API_KEY`, or `GEMINI_API_KEY`

### `memory-lancedb-pro-skill`

- This is a skill, not the plugin itself
- You must also install and configure the `memory-lancedb-pro` OpenClaw plugin
- Provider keys depend on the configuration plan you choose inside the skill docs

## 5. Configure Environment Variables

Typical variables used by this bundle:

```text
TAVILY_API_KEY
OPENAI_API_KEY
ANTHROPIC_API_KEY
XAI_API_KEY
GEMINI_API_KEY
JINA_API_KEY
SILICONFLOW_API_KEY
```

Only set the ones needed by the skills you actually use.

For `tavily-search`, start from the sample file:

```text
tavily-search/.env.example
```

Do not commit a real `.env` file back into git.

## 6. Restart and Verify

After copying skills and setting dependencies:

1. Restart OpenClaw or the runtime that enumerates workspace skills.
2. Ask the agent to perform a task that should trigger one of the installed skills.
3. If a skill relies on a CLI or API key, verify those dependencies first.

## Windows Notes

- `video-frames/scripts/frame.sh` is Bash-based. On Windows, either:
  - run it from Git Bash, or
  - replace it with a PowerShell wrapper that calls `ffmpeg`
- Python-based skills such as `transcribe` work well on Windows if `python` and `pip` are available
- Node-based skills such as `tavily-search` work on Windows once Node.js is installed

## macOS Notes

Common installs:

```bash
brew install ffmpeg
brew install openai-whisper
```

## Linux Notes

Use your package manager for:

- `ffmpeg`
- Python 3
- Node.js

Then install Python packages with `pip`.

## Suggested Installation Order

If you want to adopt the repo gradually:

1. `multi-search-engine`
2. `video-frames`
3. `transcribe`
4. `tavily-search`
5. `summarize`
6. `openai-whisper`
7. `skill-creator`
8. `memory-lancedb-pro-skill`

## Troubleshooting

- Skill not showing up:
  Confirm you copied the entire folder and that `SKILL.md` is present at the root of that skill directory.
- Skill triggers but execution fails:
  Check missing binaries, missing Python packages, or missing environment variables.
- `memory-lancedb-pro-skill` does not do anything:
  Remember it documents how to install and configure the plugin; it does not replace the actual plugin.
