#!/usr/bin/env python3
"""Runtime helpers for skill-creator.

Provides a thin abstraction over Anthropic's `claude -p` flow and an
OpenClaw-native fallback powered by `openclaw agent`.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import uuid
from pathlib import Path


def detect_runner(preferred: str = "auto") -> str:
    """Choose the execution backend for eval/improvement scripts."""
    if preferred != "auto":
        return preferred
    if shutil.which("claude"):
        return "claude"
    if shutil.which("openclaw"):
        return "openclaw-agent"
    raise RuntimeError("No supported runner found. Expected `claude` or `openclaw` in PATH.")


def extract_json_object(text: str, required_keys: set[str] | None = None) -> dict:
    """Extract a JSON object from mixed stdout/stderr-like text.

    If `required_keys` is provided, prefer objects containing all of them.
    Otherwise prefer the largest dict payload found.
    """
    decoder = json.JSONDecoder()
    best_obj: dict | None = None
    best_len = -1
    for idx, char in enumerate(text):
        if char != "{":
            continue
        try:
            obj, end = decoder.raw_decode(text[idx:])
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        if required_keys and required_keys.issubset(obj.keys()):
            return obj
        obj_len = end
        if obj_len > best_len:
            best_obj = obj
            best_len = obj_len
    if best_obj is None:
        raise ValueError(f"No JSON object found in output:\n{text[:2000]}")
    return best_obj


def call_claude(prompt: str, model: str | None, timeout: int = 300) -> str:
    """Run `claude -p` with the prompt on stdin and return the text response."""
    cmd = ["claude", "-p", "--output-format", "text"]
    if model:
        cmd.extend(["--model", model])

    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    result = subprocess.run(
        cmd,
        input=prompt,
        capture_output=True,
        text=True,
        env=env,
        timeout=timeout,
    )
    if result.returncode != 0:
        raise RuntimeError(f"claude -p exited {result.returncode}\nstderr: {result.stderr}")
    return result.stdout


def call_openclaw_agent(
    prompt: str,
    timeout: int = 300,
    thinking: str = "minimal",
    agent_id: str = "main",
) -> tuple[str, dict]:
    """Run a one-shot OpenClaw agent turn and return (text, parsed_json)."""
    session_id = f"skill-creator-{uuid.uuid4().hex[:12]}"
    cmd = [
        "openclaw",
        "agent",
        "--agent",
        agent_id,
        "--session-id",
        session_id,
        "--message",
        prompt,
        "--json",
        "--timeout",
        str(timeout),
        "--thinking",
        thinking,
    ]
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout + 30,
    )
    payload = extract_json_object(result.stdout, required_keys={"status", "result"})
    if result.returncode != 0:
        raise RuntimeError(
            f"openclaw agent exited {result.returncode}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    if payload.get("status") != "ok":
        raise RuntimeError(f"openclaw agent returned non-ok payload:\n{json.dumps(payload, indent=2)}")
    texts: list[str] = []
    for item in payload.get("result", {}).get("payloads", []):
        text = item.get("text")
        if text:
            texts.append(text)
    return "\n".join(texts).strip(), payload


def call_runtime_text(
    prompt: str,
    runner: str = "auto",
    model: str | None = None,
    timeout: int = 300,
    openclaw_agent_id: str = "main",
    openclaw_thinking: str = "minimal",
) -> tuple[str, str]:
    """Return (text, resolved_runner) using the chosen runtime backend."""
    resolved = detect_runner(runner)
    if resolved == "claude":
        return call_claude(prompt, model=model, timeout=timeout), resolved
    if resolved == "openclaw-agent":
        text, _ = call_openclaw_agent(
            prompt,
            timeout=timeout,
            thinking=openclaw_thinking,
            agent_id=openclaw_agent_id,
        )
        return text, resolved
    raise ValueError(f"Unsupported runner: {resolved}")


def find_openclaw_workspace_root(start: Path | None = None) -> Path:
    """Find the OpenClaw workspace root by walking upward for AGENTS.md."""
    current = (start or Path.cwd()).resolve()
    for parent in [current, *current.parents]:
        if (parent / "AGENTS.md").is_file():
            return parent
    return current
