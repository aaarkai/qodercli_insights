#!/usr/bin/env python3
"""Extract session statistics from QoderCLI JSONL files."""

import json
import os
import sys
import re
from datetime import datetime, timezone
from collections import Counter, defaultdict
from pathlib import Path


def encode_path(path: str) -> str:
    """Encode a filesystem path for use in QoderCLI project directory names."""
    # QoderCLI replaces / with - and _ with -, strips leading -
    encoded = path.replace("/", "-").replace("_", "-")
    # Remove leading dash from root slash
    if encoded.startswith("-"):
        encoded = encoded[1:]
    return "-" + encoded


def find_session_dir(project_path: str) -> str:
    """Find the session directory for a given project path."""
    home = os.path.expanduser("~")
    encoded = encode_path(os.path.abspath(project_path))
    projects_dir = os.path.join(home, ".qoder", "projects")
    session_dir = os.path.join(projects_dir, encoded)
    if os.path.isdir(session_dir):
        return session_dir
    # Try to find matching directory with fuzzy matching
    if os.path.isdir(projects_dir):
        # Extract the project name part (last segment)
        project_name = os.path.basename(os.path.abspath(project_path)).replace("_", "-")
        for name in os.listdir(projects_dir):
            if project_name in name:
                return os.path.join(projects_dir, name)
        print(f"Warning: No session directory found for {project_path}", file=sys.stderr)
        print(f"  Expected: {session_dir}", file=sys.stderr)
        print(f"  Searching all projects instead...", file=sys.stderr)
        return projects_dir
    return session_dir


def parse_timestamp(ts) -> datetime:
    """Parse a timestamp from various formats."""
    if ts is None:
        return None
    if isinstance(ts, (int, float)):
        # Milliseconds
        if ts > 1e12:
            ts = ts / 1000
        return datetime.fromtimestamp(ts, tz=timezone.utc)
    if isinstance(ts, str):
        # ISO format
        try:
            return datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except ValueError:
            pass
    return None


def parse_jsonl_file(filepath: str) -> list:
    """Parse a JSONL file, skipping malformed lines."""
    messages = []
    if not os.path.isfile(filepath):
        return messages
    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
                messages.append(msg)
            except json.JSONDecodeError:
                continue
    return messages


def parse_session_metadata(filepath: str) -> dict:
    """Parse a session metadata JSON file."""
    if not os.path.isfile(filepath):
        return {}
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {}


def extract_content_text(message: dict) -> str:
    """Extract text content from a message."""
    content = message.get("message", {}).get("content", [])
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict):
                if item.get("type") == "text":
                    parts.append(item.get("text", ""))
                elif item.get("type") == "tool_use":
                    pass  # handled separately
                elif item.get("type") == "tool_result":
                    pass  # handled separately
            elif isinstance(item, str):
                parts.append(item)
        return "\n".join(parts)
    return ""


def extract_tool_calls(messages: list) -> list:
    """Extract tool call information from messages."""
    tool_calls = []
    for msg in messages:
        if msg.get("type") != "assistant":
            continue
        content = msg.get("message", {}).get("content", [])
        if not isinstance(content, list):
            continue
        for item in content:
            if isinstance(item, dict) and item.get("type") == "tool_use":
                tool_calls.append({
                    "name": item.get("name", "unknown"),
                    "input": item.get("input", {}),
                    "id": item.get("id", ""),
                })
    return tool_calls


def extract_tool_errors(messages: list) -> list:
    """Extract tool error information from messages."""
    errors = []
    for msg in messages:
        if msg.get("type") != "user":
            continue
        content = msg.get("message", {}).get("content", [])
        if not isinstance(content, list):
            continue
        for item in content:
            if isinstance(item, dict) and item.get("type") == "tool_result":
                if item.get("is_error"):
                    error_text = ""
                    result_content = item.get("content", "")
                    if isinstance(result_content, list):
                        error_text = " ".join(
                            c.get("text", "") for c in result_content
                            if isinstance(c, dict) and c.get("type") == "text"
                        )
                    elif isinstance(result_content, str):
                        error_text = result_content
                    errors.append({
                        "tool_name": item.get("tool_use_id", "unknown"),
                        "error_text": error_text[:200],
                    })
    return errors


def classify_user_intent(text: str) -> str:
    """Classify the intent of a user message."""
    text_lower = text.lower()

    # Code help patterns
    code_patterns = ["implement", "create", "write", "fix", "bug", "error in",
                     "refactor", "add feature", "function", "class", "code"]
    if any(p in text_lower for p in code_patterns):
        return "code-help"

    # Troubleshooting patterns
    trouble_patterns = ["why isn't", "why is", "doesn't work", "failed",
                        "error:", "issue", "problem", "troubleshoot", "debug"]
    if any(p in text_lower for p in trouble_patterns):
        return "troubleshooting"

    # Plugin/tool installation patterns
    install_patterns = ["install", "setup", "configure", "plugin", "skill",
                        "extension", "add tool", "/install"]
    if any(p in text_lower for p in install_patterns):
        return "plugin-installation"

    # Configuration patterns
    config_patterns = ["config", "setting", "setup", "environment",
                       "variable", "env", ".env"]
    if any(p in text_lower for p in config_patterns):
        return "configuration"

    # Conceptual question patterns
    conceptual_patterns = ["what is", "how does", "explain", "difference between",
                           "compare", "when to use", "best practice", "pattern"]
    if any(p in text_lower for p in conceptual_patterns):
        return "conceptual-question"

    return "other"


def detect_language_from_content(messages: list) -> dict:
    """Detect programming languages from code blocks in messages."""
    lang_counts = Counter()
    code_fence_pattern = re.compile(r"```(\w+)")

    for msg in messages:
        text = extract_content_text(msg)
        fences = code_fence_pattern.findall(text)
        for lang in fences:
            lang_counts[lang.lower()] += 1

    # Also check file extensions in tool calls
    for msg in messages:
        content = msg.get("message", {}).get("content", [])
        if isinstance(content, list):
            for item in content:
                if isinstance(item, dict):
                    if item.get("type") == "tool_use":
                        inp = item.get("input", {})
                        path = inp.get("file_path", "") or inp.get("path", "")
                        if path:
                            ext = os.path.splitext(path)[1].lower()
                            ext_map = {
                                ".py": "python", ".js": "javascript", ".ts": "typescript",
                                ".tsx": "typescript", ".rs": "rust", ".go": "go",
                                ".java": "java", ".c": "c", ".cpp": "cpp", ".h": "c",
                                ".sh": "shell", ".bash": "shell", ".zsh": "shell",
                                ".html": "html", ".css": "css", ".md": "markdown",
                                ".json": "json", ".yaml": "yaml", ".yml": "yaml",
                                ".toml": "toml", ".sql": "sql",
                            }
                            if ext in ext_map:
                                lang_counts[ext_map[ext]] += 1
                    elif item.get("type") == "tool_result":
                        # Check content for language indicators
                        result_text = ""
                        rc = item.get("content", "")
                        if isinstance(rc, list):
                            result_text = " ".join(
                                c.get("text", "") for c in rc
                                if isinstance(c, dict) and c.get("type") == "text"
                            )
                        elif isinstance(rc, str):
                            result_text = rc
                        fences = code_fence_pattern.findall(result_text)
                        for lang in fences:
                            lang_counts[lang.lower()] += 1

    return dict(lang_counts)


def classify_session_type(messages: list) -> str:
    """Classify the type of a session based on message patterns."""
    user_messages = [m for m in messages if m.get("type") == "user" and not m.get("isMeta")]
    assistant_messages = [m for m in messages if m.get("type") == "assistant"]

    if len(user_messages) <= 2:
        return "quick-question"

    intents = set()
    for msg in user_messages:
        text = extract_content_text(msg)
        if text:
            intents.add(classify_user_intent(text))

    if len(intents) >= 3:
        return "multi-task"
    elif len(user_messages) > 10:
        # Check for iterative refinement pattern
        if len(intents) == 1 and list(intents)[0] == "code-help":
            return "iterative-refinement"
        return "multi-task"
    else:
        return "single-task"


def compute_response_times(messages: list) -> list:
    """Compute response times between assistant and next user message."""
    times = []
    last_assistant_ts = None

    for msg in messages:
        ts = parse_timestamp(msg.get("timestamp"))
        if ts is None:
            continue

        if msg.get("type") == "assistant":
            last_assistant_ts = ts
        elif msg.get("type") == "user" and not msg.get("isMeta"):
            if last_assistant_ts is not None:
                delta = (ts - last_assistant_ts).total_seconds()
                if 0 < delta < 3600:  # Reasonable range
                    times.append(delta)
            last_assistant_ts = None

    return times


def compute_time_of_day(messages: list) -> dict:
    """Compute hour distribution of user messages."""
    hour_counts = Counter()
    for msg in messages:
        if msg.get("type") != "user" or msg.get("isMeta"):
            continue
        ts = parse_timestamp(msg.get("timestamp"))
        if ts:
            hour_counts[ts.hour] += 1
    return {str(h): c for h, c in sorted(hour_counts.items())}


def detect_friction_patterns(messages: list) -> list:
    """Detect friction events in a session."""
    frictions = []

    # Tool errors
    errors = extract_tool_errors(messages)
    for err in errors:
        error_text = err["error_text"].lower()
        category = "other"
        if "interrupt" in error_text or "cancel" in error_text:
            category = "interrupted"
        elif "not found" in error_text or "no such" in error_text:
            category = "file-not-found"
        elif "reject" in error_text or "denied" in error_text:
            category = "user-rejected"
        elif "fail" in error_text or "error" in error_text:
            category = "command-failed"
        frictions.append({
            "type": "tool-error",
            "category": category,
            "detail": err["error_text"][:100],
        })

    # User corrections (user message after assistant that seems corrective)
    correction_patterns = ["不对", "not quite", "actually", "no, i meant",
                           "wrong", "incorrect", "that's not", "thats not",
                           "i said", "i meant", "not that", "don't", "dont "]
    for i, msg in enumerate(messages):
        if msg.get("type") == "user" and not msg.get("isMeta"):
            text = extract_content_text(msg).lower()
            if any(p in text for p in correction_patterns):
                frictions.append({
                    "type": "user-correction",
                    "detail": text[:100],
                })

    return frictions


def detect_big_wins(messages: list, session_meta: dict) -> list:
    """Detect significant achievements in a session."""
    wins = []
    tool_calls = extract_tool_calls(messages)

    # Count successful writes
    write_count = sum(1 for tc in tool_calls if tc["name"] in ("Write", "Edit"))
    if write_count >= 3:
        wins.append({
            "type": "file-creation",
            "detail": f"Created/edited {write_count} files",
        })

    # Git commits
    for tc in tool_calls:
        if tc["name"] == "Bash":
            inp = tc.get("input", {})
            cmd = inp.get("command", "") if isinstance(inp, dict) else str(inp)
            if "git commit" in cmd or "git push" in cmd:
                wins.append({
                    "type": "code-commit",
                    "detail": f"Committed code: {cmd[:80]}",
                })
                break

    # Multi-step completion (TodoWrite with completed items)
    for msg in messages:
        if msg.get("type") == "assistant":
            content = msg.get("message", {}).get("content", [])
            if isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and item.get("type") == "tool_use":
                        if item.get("name") == "TodoWrite":
                            todos = item.get("input", {}).get("todos", [])
                            done = sum(1 for t in todos if t.get("status") == "done")
                            if done >= 3:
                                wins.append({
                                    "type": "multi-step-completion",
                                    "detail": f"Completed {done} tasks",
                                })

    # High-impact session
    tool_call_count = session_meta.get("total_tool_call_times", len(tool_calls))
    error_count = len(extract_tool_errors(messages))
    if tool_call_count > 50 and error_count < tool_call_count * 0.1:
        wins.append({
            "type": "high-impact",
            "detail": f"High-volume session: {tool_call_count} tool calls, {error_count} errors",
        })

    return wins


def detect_multi_clauding(sessions: list) -> dict:
    """Detect parallel session usage (multi-clauding)."""
    if len(sessions) < 2:
        return {"overlap_events": 0, "sessions_involved": 0, "message_percentage": 0}

    # Sort by created_at
    sorted_sessions = sorted(sessions, key=lambda s: s.get("created_at", 0))

    overlap_events = 0
    sessions_involved = set()

    for i, s1 in enumerate(sorted_sessions):
        start1 = s1.get("created_at", 0)
        end1 = s1.get("updated_at", 0)
        if start1 == 0 or end1 == 0:
            continue
        for j, s2 in enumerate(sorted_sessions):
            if j <= i:
                continue
            start2 = s2.get("created_at", 0)
            end2 = s2.get("updated_at", 0)
            if start2 == 0 or end2 == 0:
                continue
            # Check overlap
            if start1 < end2 and start2 < end1:
                overlap_events += 1
                sessions_involved.add(i)
                sessions_involved.add(j)

    total_messages = sum(s.get("message_count", 0) for s in sessions)
    involved_messages = sum(
        sessions[i].get("message_count", 0) for i in sessions_involved
    )
    msg_pct = (involved_messages / total_messages * 100) if total_messages > 0 else 0

    return {
        "overlap_events": overlap_events,
        "sessions_involved": len(sessions_involved),
        "message_percentage": round(msg_pct, 1),
    }


def process_session(session_dir: str, jsonl_path: str, meta_path: str) -> dict:
    """Process a single session and return its stats."""
    session_id = os.path.basename(jsonl_path).replace(".jsonl", "")

    # Parse data
    messages = parse_jsonl_file(jsonl_path)
    meta = parse_session_metadata(meta_path)

    if not messages and not meta:
        return None

    # Basic counts
    user_messages = [m for m in messages if m.get("type") == "user" and not m.get("isMeta")]
    assistant_messages = [m for m in messages if m.get("type") == "assistant"]
    meta_messages = [m for m in messages if m.get("isMeta")]

    # Tool analysis
    tool_calls = extract_tool_calls(messages)
    tool_names = Counter(tc["name"] for tc in tool_calls)
    tool_errors = extract_tool_errors(messages)

    # Language detection
    languages = detect_language_from_content(messages)

    # User intents
    intents = Counter()
    for msg in user_messages:
        text = extract_content_text(msg)
        if text:
            intents[classify_user_intent(text)] += 1

    # Response times
    response_times = compute_response_times(messages)

    # Time of day
    time_of_day = compute_time_of_day(messages)

    # Session type
    session_type = classify_session_type(messages)

    # Friction and wins
    frictions = detect_friction_patterns(messages)
    wins = detect_big_wins(messages, meta)

    # Timestamps
    created_at = meta.get("created_at", 0)
    updated_at = meta.get("updated_at", 0)
    if not created_at and messages:
        first_ts = parse_timestamp(messages[0].get("timestamp"))
        if first_ts:
            created_at = int(first_ts.timestamp() * 1000)
    if not updated_at and messages:
        last_ts = parse_timestamp(messages[-1].get("timestamp"))
        if last_ts:
            updated_at = int(last_ts.timestamp() * 1000)

    return {
        "id": session_id,
        "title": meta.get("title", session_id[:8]),
        "created_at": created_at,
        "updated_at": updated_at,
        "message_count": len(messages),
        "user_messages": len(user_messages),
        "assistant_messages": len(assistant_messages),
        "meta_messages": len(meta_messages),
        "tool_calls": len(tool_calls),
        "model_calls": meta.get("total_model_call_times", 0),
        "tools_used": dict(tool_names),
        "tool_errors": len(tool_errors),
        "languages": languages,
        "user_intents": dict(intents),
        "response_times": response_times,
        "time_of_day": time_of_day,
        "session_type": session_type,
        "friction_events": frictions,
        "win_events": wins,
        "context_usage_ratio": meta.get("context_usage_ratio", 0),
        "has_subagents": False,
        "subagent_count": 0,
    }


def scan_sessions(session_dir: str) -> list:
    """Scan a session directory and process all sessions."""
    sessions = []

    if not os.path.isdir(session_dir):
        return sessions

    # Find all JSONL files (but not -session.json files)
    jsonl_files = []
    meta_files = {}

    for name in os.listdir(session_dir):
        if name.endswith(".jsonl"):
            jsonl_files.append(name)
        elif name.endswith("-session.json"):
            session_id = name.replace("-session.json", "")
            meta_files[session_id] = os.path.join(session_dir, name)

    for jsonl_name in sorted(jsonl_files):
        session_id = jsonl_name.replace(".jsonl", "")
        jsonl_path = os.path.join(session_dir, jsonl_name)
        meta_path = meta_files.get(session_id, "")

        result = process_session(session_dir, jsonl_path, meta_path)
        if result:
            # Check for subagents
            subagent_dir = os.path.join(session_dir, session_id, "subagents")
            if os.path.isdir(subagent_dir):
                subagent_files = [f for f in os.listdir(subagent_dir) if f.endswith(".jsonl")]
                result["has_subagents"] = len(subagent_files) > 0
                result["subagent_count"] = len(subagent_files)
            sessions.append(result)

    return sessions


def aggregate_stats(sessions: list) -> dict:
    """Aggregate statistics across all sessions."""
    if not sessions:
        return {}

    # Tool distribution
    tool_dist = Counter()
    error_dist = Counter()
    intent_dist = Counter()
    type_dist = Counter()
    lang_dist = Counter()
    all_response_times = []
    time_of_day_raw = Counter()

    friction_summary = defaultdict(lambda: {"count": 0, "examples": []})
    wins_summary = []

    for s in sessions:
        # Tools
        for tool, count in s.get("tools_used", {}).items():
            tool_dist[tool] += count

        # Tool errors - categorize
        for fe in s.get("friction_events", []):
            if fe["type"] == "tool-error":
                cat = fe.get("category", "other")
                error_dist[cat] += 1
                if len(friction_summary[cat]["examples"]) < 3:
                    friction_summary[cat]["examples"].append(fe.get("detail", "")[:80])
            elif fe["type"] == "user-correction":
                friction_summary["misunderstood-request"]["count"] += 1
                if len(friction_summary["misunderstood-request"]["examples"]) < 3:
                    friction_summary["misunderstood-request"]["examples"].append(
                        fe.get("detail", "")[:80]
                    )

        # Intents
        for intent, count in s.get("user_intents", {}).items():
            intent_dist[intent] += count

        # Session types
        type_dist[s.get("session_type", "unknown")] += 1

        # Languages
        for lang, count in s.get("languages", {}).items():
            lang_dist[lang] += count

        # Response times
        all_response_times.extend(s.get("response_times", []))

        # Time of day
        for hour, count in s.get("time_of_day", {}).items():
            time_of_day_raw[hour] += count

        # Wins
        for w in s.get("win_events", []):
            wins_summary.append({
                "type": w["type"],
                "detail": w["detail"],
                "session_id": s["id"],
                "session_title": s["title"],
            })

    # Response time percentiles
    rt_stats = {}
    if all_response_times:
        sorted_rt = sorted(all_response_times)
        n = len(sorted_rt)
        rt_stats = {
            "median": round(sorted_rt[n // 2], 1),
            "avg": round(sum(sorted_rt) / n, 1),
            "p90": round(sorted_rt[int(n * 0.9)], 1) if n > 10 else round(sorted_rt[-1], 1),
        }

    # Multi-clauding
    multi_clauding = detect_multi_clauding(sessions)

    # Top projects (by session count - for now all from same dir)
    project_counts = Counter(s.get("title", "unknown") for s in sessions)
    top_projects = [
        {"name": name, "sessions": count}
        for name, count in project_counts.most_common(10)
    ]

    # Friction summary to list
    friction_list = [
        {"category": cat, "count": data["count"], "examples": data["examples"]}
        for cat, data in sorted(friction_summary.items(), key=lambda x: -x[1]["count"])
    ]

    return {
        "tool_distribution": dict(tool_dist.most_common(20)),
        "error_distribution": dict(error_dist.most_common(10)),
        "intent_distribution": dict(intent_dist.most_common(10)),
        "session_type_distribution": dict(type_dist.most_common()),
        "language_distribution": dict(lang_dist.most_common(10)),
        "response_time_percentiles": rt_stats,
        "time_of_day_raw": dict(time_of_day_raw),
        "multi_clauding": multi_clauding,
        "top_projects": top_projects,
        "friction_summary": friction_list,
        "wins_summary": wins_summary,
    }


def main():
    """Main entry point."""
    project_path = sys.argv[1] if len(sys.argv) > 1 else "."

    session_dir = find_session_dir(project_path)

    if not os.path.isdir(session_dir):
        print(json.dumps({"error": f"Session directory not found: {session_dir}"}))
        sys.exit(1)

    sessions = scan_sessions(session_dir)

    if not sessions:
        print(json.dumps({"error": "No sessions found"}))
        sys.exit(1)

    # Global stats
    total_messages = sum(s["message_count"] for s in sessions)
    total_user = sum(s["user_messages"] for s in sessions)
    total_assistant = sum(s["assistant_messages"] for s in sessions)
    total_tools = sum(s["tool_calls"] for s in sessions)
    total_errors = sum(s["tool_errors"] for s in sessions)

    timestamps = []
    for s in sessions:
        if s["created_at"]:
            timestamps.append(s["created_at"])
        if s["updated_at"]:
            timestamps.append(s["updated_at"])

    if timestamps:
        start_ts = min(timestamps)
        end_ts = max(timestamps)
        start_dt = parse_timestamp(start_ts)
        end_dt = parse_timestamp(end_ts)
        date_range = {
            "start": start_dt.strftime("%Y-%m-%d") if start_dt else "unknown",
            "end": end_dt.strftime("%Y-%m-%d") if end_dt else "unknown",
        }
        active_days = len(set(
            parse_timestamp(ts).strftime("%Y-%m-%d")
            for ts in timestamps
            if parse_timestamp(ts)
        ))
    else:
        date_range = {"start": "unknown", "end": "unknown"}
        active_days = 0

    messages_per_day = round(total_messages / active_days, 1) if active_days > 0 else 0

    # Aggregated stats
    aggregated = aggregate_stats(sessions)

    # Build output
    output = {
        "global": {
            "total_sessions": len(sessions),
            "total_messages": total_messages,
            "total_user_messages": total_user,
            "total_assistant_messages": total_assistant,
            "total_tool_calls": total_tools,
            "total_tool_errors": total_errors,
            "date_range": date_range,
            "active_days": active_days,
            "messages_per_day": messages_per_day,
        },
        "sessions": sessions,
        "aggregated": aggregated,
    }

    # Write to stats.json in the skill directory
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_path = os.path.join(script_dir, "stats.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    # Also print summary to stdout
    print(f"Stats written to: {output_path}")
    print(f"Found {len(sessions)} sessions, {total_messages} messages")
    print(f"Date range: {date_range['start']} to {date_range['end']}")
    print(f"Active days: {active_days}")

    return output


if __name__ == "__main__":
    main()
