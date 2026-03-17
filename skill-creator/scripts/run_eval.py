#!/usr/bin/env python3
from __future__ import annotations

"""Run trigger evaluation for a skill description.

Supports two backends:
- `claude`: legacy direct trigger testing via `claude -p`
- `openclaw-agent`: OpenClaw-native judge mode that asks the configured agent
  whether the skill should be consulted for a query
"""

import argparse
import json
import os
import select
import subprocess
import sys
import time
import uuid
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from scripts.runtime_client import detect_runner, extract_json_object, find_openclaw_workspace_root
    from scripts.utils import parse_skill_md
else:
    from scripts.runtime_client import detect_runner, extract_json_object, find_openclaw_workspace_root
    from scripts.utils import parse_skill_md


def find_project_root() -> Path:
    """Find the project root by walking up from cwd looking for .claude/.

    Mimics how Claude Code discovers its project root, so the command file
    we create ends up where claude -p will look for it.
    """
    current = Path.cwd()
    for parent in [current, *current.parents]:
        if (parent / ".claude").is_dir():
            return parent
    return current


def run_single_query_openclaw(
    query: str,
    skill_name: str,
    skill_description: str,
    timeout: int,
    _project_root: str,
    _model: str | None = None,
    openclaw_agent_id: str = "main",
    openclaw_thinking: str = "off",
) -> tuple[bool, float | None, str]:
    """Use OpenClaw's configured agent as a skill-trigger judge."""
    session_id = f"skill-eval-{uuid.uuid4().hex[:12]}"
    prompt = f"""You are evaluating whether a single OpenClaw skill should trigger for a user query.

Decide based ONLY on:
- the skill name
- the skill description
- the user query

Treat this as a routing decision:
- return true if consulting this skill would materially help because it is specialized or workflow-specific
- return false if the query is too generic, adjacent-but-not-right, or does not clearly benefit from this skill

Skill name: {skill_name}
Skill description: {skill_description}
User query: {query}

Reply with JSON only:
{{"should_use": true, "confidence": 0.0, "reason": "short explanation"}}
"""
    cmd = [
        "openclaw",
        "agent",
        "--agent",
        openclaw_agent_id,
        "--session-id",
        session_id,
        "--message",
        prompt,
        "--json",
        "--timeout",
        str(timeout),
        "--thinking",
        openclaw_thinking,
    ]
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=timeout + 30,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"openclaw agent exited {result.returncode}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    payload = extract_json_object(result.stdout, required_keys={"status", "result"})
    if payload.get("status") != "ok":
        raise RuntimeError(f"openclaw agent returned non-ok payload:\n{json.dumps(payload, indent=2)}")
    texts = [
        item.get("text", "")
        for item in payload.get("result", {}).get("payloads", [])
        if item.get("text")
    ]
    response_text = "\n".join(texts).strip()
    parsed = extract_json_object(response_text, required_keys={"should_use"})
    should_use = bool(parsed.get("should_use"))
    confidence_raw = parsed.get("confidence")
    try:
        confidence = float(confidence_raw) if confidence_raw is not None else None
    except (TypeError, ValueError):
        confidence = None
    reason = str(parsed.get("reason", "")).strip()
    return should_use, confidence, reason


def run_single_query(
    query: str,
    skill_name: str,
    skill_description: str,
    timeout: int,
    project_root: str,
    model: str | None = None,
    runner: str = "auto",
    openclaw_agent_id: str = "main",
    openclaw_thinking: str = "off",
) -> tuple[bool, float | None, str]:
    """Run a single query and return whether the skill was triggered.

    Creates a command file in .claude/commands/ so it appears in Claude's
    available_skills list, then runs `claude -p` with the raw query.
    Uses --include-partial-messages to detect triggering early from
    stream events (content_block_start) rather than waiting for the
    full assistant message, which only arrives after tool execution.
    """
    resolved_runner = detect_runner(runner)
    if resolved_runner == "openclaw-agent":
        return run_single_query_openclaw(
            query,
            skill_name,
            skill_description,
            timeout,
            project_root,
            model,
            openclaw_agent_id=openclaw_agent_id,
            openclaw_thinking=openclaw_thinking,
        )

    unique_id = uuid.uuid4().hex[:8]
    clean_name = f"{skill_name}-skill-{unique_id}"
    project_commands_dir = Path(project_root) / ".claude" / "commands"
    command_file = project_commands_dir / f"{clean_name}.md"

    try:
        project_commands_dir.mkdir(parents=True, exist_ok=True)
        # Use YAML block scalar to avoid breaking on quotes in description
        indented_desc = "\n  ".join(skill_description.split("\n"))
        command_content = (
            f"---\n"
            f"description: |\n"
            f"  {indented_desc}\n"
            f"---\n\n"
            f"# {skill_name}\n\n"
            f"This skill handles: {skill_description}\n"
        )
        command_file.write_text(command_content)

        cmd = [
            "claude",
            "-p", query,
            "--output-format", "stream-json",
            "--verbose",
            "--include-partial-messages",
        ]
        if model:
            cmd.extend(["--model", model])

        # Remove CLAUDECODE env var to allow nesting claude -p inside a
        # Claude Code session. The guard is for interactive terminal conflicts;
        # programmatic subprocess usage is safe.
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}

        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=project_root,
            env=env,
        )

        triggered = False
        start_time = time.time()
        buffer = ""
        # Track state for stream event detection
        pending_tool_name = None
        accumulated_json = ""

        try:
            while time.time() - start_time < timeout:
                if process.poll() is not None:
                    remaining = process.stdout.read()
                    if remaining:
                        buffer += remaining.decode("utf-8", errors="replace")
                    break

                ready, _, _ = select.select([process.stdout], [], [], 1.0)
                if not ready:
                    continue

                chunk = os.read(process.stdout.fileno(), 8192)
                if not chunk:
                    break
                buffer += chunk.decode("utf-8", errors="replace")

                while "\n" in buffer:
                    line, buffer = buffer.split("\n", 1)
                    line = line.strip()
                    if not line:
                        continue

                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue

                    # Early detection via stream events
                    if event.get("type") == "stream_event":
                        se = event.get("event", {})
                        se_type = se.get("type", "")

                        if se_type == "content_block_start":
                            cb = se.get("content_block", {})
                            if cb.get("type") == "tool_use":
                                tool_name = cb.get("name", "")
                                if tool_name in ("Skill", "Read"):
                                    pending_tool_name = tool_name
                                    accumulated_json = ""
                                else:
                                    return False

                        elif se_type == "content_block_delta" and pending_tool_name:
                            delta = se.get("delta", {})
                            if delta.get("type") == "input_json_delta":
                                accumulated_json += delta.get("partial_json", "")
                                if clean_name in accumulated_json:
                                    return True, None, "Detected skill tool-use in claude stream events"

                        elif se_type in ("content_block_stop", "message_stop"):
                            if pending_tool_name:
                                matched = clean_name in accumulated_json
                                return matched, None, "Detected skill tool-use in claude stream events" if matched else "No matching skill tool-use found"
                            if se_type == "message_stop":
                                return False, None, "Message stopped without matching skill tool-use"

                    # Fallback: full assistant message
                    elif event.get("type") == "assistant":
                        message = event.get("message", {})
                        for content_item in message.get("content", []):
                            if content_item.get("type") != "tool_use":
                                continue
                            tool_name = content_item.get("name", "")
                            tool_input = content_item.get("input", {})
                            if tool_name == "Skill" and clean_name in tool_input.get("skill", ""):
                                triggered = True
                            elif tool_name == "Read" and clean_name in tool_input.get("file_path", ""):
                                triggered = True
                            return triggered, None, "Detected matching tool call in full assistant message" if triggered else "No matching skill tool call in assistant message"

                    elif event.get("type") == "result":
                        return triggered, None, "Reached result event"
        finally:
            # Clean up process on any exit path (return, exception, timeout)
            if process.poll() is None:
                process.kill()
                process.wait()

        return triggered, None, "Process completed without explicit trigger signal"
    finally:
        if command_file.exists():
            command_file.unlink()


def run_eval(
    eval_set: list[dict],
    skill_name: str,
    description: str,
    num_workers: int,
    timeout: int,
    project_root: Path,
    runs_per_query: int = 1,
    trigger_threshold: float = 0.5,
    model: str | None = None,
    runner: str = "auto",
    openclaw_agent_id: str = "main",
    openclaw_thinking: str = "off",
) -> dict:
    """Run the full eval set and return results."""
    results = []
    resolved_runner = detect_runner(runner)

    with ProcessPoolExecutor(max_workers=num_workers) as executor:
        future_to_info = {}
        for item in eval_set:
            for run_idx in range(runs_per_query):
                future = executor.submit(
                    run_single_query,
                    item["query"],
                    skill_name,
                    description,
                    timeout,
                    str(project_root),
                    model,
                    resolved_runner,
                    openclaw_agent_id,
                    openclaw_thinking,
                )
                future_to_info[future] = (item, run_idx)

        query_triggers: dict[str, list[bool]] = {}
        query_items: dict[str, dict] = {}
        query_confidences: dict[str, list[float | None]] = {}
        query_reasons: dict[str, list[str]] = {}
        for future in as_completed(future_to_info):
            item, _ = future_to_info[future]
            query = item["query"]
            query_items[query] = item
            if query not in query_triggers:
                query_triggers[query] = []
                query_confidences[query] = []
                query_reasons[query] = []
            try:
                triggered, confidence, reason = future.result()
                query_triggers[query].append(triggered)
                query_confidences[query].append(confidence)
                query_reasons[query].append(reason)
            except Exception as e:
                print(f"Warning: query failed: {e}", file=sys.stderr)
                query_triggers[query].append(False)
                query_confidences[query].append(None)
                query_reasons[query].append(f"Runner error: {e}")

    for query, triggers in query_triggers.items():
        item = query_items[query]
        trigger_rate = sum(triggers) / len(triggers)
        confidence_values = [c for c in query_confidences[query] if c is not None]
        should_trigger = item["should_trigger"]
        if should_trigger:
            did_pass = trigger_rate >= trigger_threshold
        else:
            did_pass = trigger_rate < trigger_threshold
        results.append({
            "query": query,
            "should_trigger": should_trigger,
            "trigger_rate": trigger_rate,
            "triggers": sum(triggers),
            "runs": len(triggers),
            "pass": did_pass,
            "runner": resolved_runner,
            "avg_confidence": (sum(confidence_values) / len(confidence_values)) if confidence_values else None,
            "reasons": query_reasons[query],
        })

    passed = sum(1 for r in results if r["pass"])
    total = len(results)

    return {
        "skill_name": skill_name,
        "description": description,
        "runner": resolved_runner,
        "results": results,
        "summary": {
            "total": total,
            "passed": passed,
            "failed": total - passed,
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Run trigger evaluation for a skill description")
    parser.add_argument("--eval-set", required=True, help="Path to eval set JSON file")
    parser.add_argument("--skill-path", required=True, help="Path to skill directory")
    parser.add_argument("--description", default=None, help="Override description to test")
    parser.add_argument("--num-workers", type=int, default=10, help="Number of parallel workers")
    parser.add_argument("--timeout", type=int, default=30, help="Timeout per query in seconds")
    parser.add_argument("--runs-per-query", type=int, default=3, help="Number of runs per query")
    parser.add_argument("--trigger-threshold", type=float, default=0.5, help="Trigger rate threshold")
    parser.add_argument("--model", default=None, help="Model to use for claude -p (ignored by openclaw-agent runner)")
    parser.add_argument("--runner", choices=["auto", "claude", "openclaw-agent"], default="auto", help="Evaluation backend")
    parser.add_argument("--openclaw-agent-id", default="main", help="Agent id used by openclaw-agent runner")
    parser.add_argument("--openclaw-thinking", choices=["off", "minimal", "low", "medium", "high"], default="off", help="Thinking level for openclaw-agent runner")
    parser.add_argument("--verbose", action="store_true", help="Print progress to stderr")
    args = parser.parse_args()

    eval_set = json.loads(Path(args.eval_set).read_text())
    skill_path = Path(args.skill_path)

    if not (skill_path / "SKILL.md").exists():
        print(f"Error: No SKILL.md found at {skill_path}", file=sys.stderr)
        sys.exit(1)

    name, original_description, content = parse_skill_md(skill_path)
    description = args.description or original_description
    project_root = find_project_root() if detect_runner(args.runner) == "claude" else find_openclaw_workspace_root()

    if args.verbose:
        print(f"Evaluating: {description}", file=sys.stderr)

    output = run_eval(
        eval_set=eval_set,
        skill_name=name,
        description=description,
        num_workers=args.num_workers,
        timeout=args.timeout,
        project_root=project_root,
        runs_per_query=args.runs_per_query,
        trigger_threshold=args.trigger_threshold,
        model=args.model,
        runner=args.runner,
        openclaw_agent_id=args.openclaw_agent_id,
        openclaw_thinking=args.openclaw_thinking,
    )

    if args.verbose:
        summary = output["summary"]
        print(f"Results: {summary['passed']}/{summary['total']} passed", file=sys.stderr)
        for r in output["results"]:
            status = "PASS" if r["pass"] else "FAIL"
            rate_str = f"{r['triggers']}/{r['runs']}"
            print(f"  [{status}] rate={rate_str} expected={r['should_trigger']}: {r['query'][:70]}", file=sys.stderr)

    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
