#!/usr/bin/env python3
"""Summarize per-turn timing and token usage from a Claude Code session transcript.

A "turn" starts at each transcript record where a human-originated prompt
arrives (`type == "user"` and `message.content` is a plain string — this
covers both text the person actually typed and synthetic entries Claude Code
injects for local slash commands, which get their own turn like any other).
Everything between one such record and the next belongs to that turn.

For each turn this reports:
  - the time from the prompt arriving to the agent's last reply in that turn
    ("agent time spent")
  - the time from that reply to the *next* turn's prompt arriving
    ("human think time" — the person reading/deciding what to do next)
  - summed token usage (input/output/cache-write/cache-read) across every
    assistant reply in the turn

Output is a markdown table + totals footer, printed to stdout. Pipe it into
a SESSION_LOG.md file (see CLAUDE.md's "Session Logging" section for the
rotation convention).

Usage:
    uv run python scripts/session_timing.py <session-id-or-path>
    uv run python scripts/session_timing.py <session-id-or-path> \\
        --prior-summary SESSION_LOG_prior_totals.json
    uv run python scripts/session_timing.py <session-id-or-path> \\
        --skip-duplicate 9 --prior-summary SESSION_LOG_prior_totals.json

--prior-summary folds a prior log's totals into this run's, adding a
"Combined Summary" section — use it after rotating to a new log file (see
CLAUDE.md's "Session Logging" section). --skip-duplicate excludes one turn
number from this run's table and totals entirely; it's independent of
--prior-summary and mainly useful right after a context-compaction boundary,
where the continued-session turn can double-count time/tokens already
captured at the end of the previous log.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

AGENT_TIME_IMPLAUSIBLE_SECONDS = 30 * 60
THINK_TIME_OUTLIER_SECONDS = 15 * 60
PROMPT_TRUNCATE_LEN = 80


@dataclass
class Turn:
    number: int
    prompt: str
    started_at: datetime
    agent_ended_at: datetime | None
    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_tokens: int = 0
    cache_read_tokens: int = 0

    @property
    def agent_seconds(self) -> float | None:
        if self.agent_ended_at is None:
            return None
        return (self.agent_ended_at - self.started_at).total_seconds()


@dataclass
class PriorSummary:
    through_turn: int = 0
    total_turns: int = 0
    total_agent_seconds: float = 0.0
    total_think_seconds: float = 0.0
    outlier_turns_excluded: int = 0
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cache_creation_tokens: int = 0
    total_cache_read_tokens: int = 0

    @classmethod
    def load(cls, path: Path) -> PriorSummary:
        data = json.loads(path.read_text())
        return cls(**{k: data[k] for k in cls.__dataclass_fields__ if k in data})


def find_transcript(session_id_or_path: str) -> Path:
    candidate = Path(session_id_or_path).expanduser()
    if candidate.is_file():
        return candidate

    projects_root = Path.home() / ".claude" / "projects"
    matches = sorted(projects_root.glob(f"*/{session_id_or_path}.jsonl"))
    if not matches:
        raise SystemExit(
            f"No transcript found for {session_id_or_path!r} under {projects_root}"
        )
    if len(matches) > 1:
        joined = "\n  ".join(str(m) for m in matches)
        raise SystemExit(
            f"Multiple transcripts match {session_id_or_path!r}:\n  {joined}"
        )
    return matches[0]


def _parse_timestamp(raw: str) -> datetime:
    return datetime.fromisoformat(raw.replace("Z", "+00:00"))


def _truncate(text: str, length: int = PROMPT_TRUNCATE_LEN) -> str:
    collapsed = " ".join(text.split())
    if len(collapsed) <= length:
        return collapsed
    return collapsed[: length - 1].rstrip() + "…"


def _prompt_text(record: dict) -> str:
    if record.get("isCompactSummary"):
        return "[Session continued from previous conversation — context compacted]"
    content = record.get("message", {}).get("content", "")
    return _truncate(content if isinstance(content, str) else "")


def load_turns(transcript: Path) -> list[Turn]:
    records = []
    with transcript.open() as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    turns: list[Turn] = []
    current: Turn | None = None
    number = 0

    for record in records:
        rtype = record.get("type")

        if rtype == "user" and isinstance(
            record.get("message", {}).get("content"), str
        ):
            number += 1
            current = Turn(
                number=number,
                prompt=_prompt_text(record),
                started_at=_parse_timestamp(record["timestamp"]),
                agent_ended_at=None,
            )
            turns.append(current)
            continue

        if rtype == "assistant" and current is not None:
            current.agent_ended_at = _parse_timestamp(record["timestamp"])
            usage = record.get("message", {}).get("usage", {})
            current.input_tokens += usage.get("input_tokens", 0)
            current.output_tokens += usage.get("output_tokens", 0)
            current.cache_creation_tokens += usage.get("cache_creation_input_tokens", 0)
            current.cache_read_tokens += usage.get("cache_read_input_tokens", 0)

    return turns


def _format_duration(seconds: float) -> str:
    seconds = int(round(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"


@dataclass
class Totals:
    turns: int = 0
    agent_seconds: float = 0.0
    think_seconds: float = 0.0
    think_samples: int = 0
    outlier_turns: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_tokens: int = 0
    cache_read_tokens: int = 0
    excluded: list[int] = field(default_factory=list)


def render_report(
    turns: list[Turn], skip_duplicate: int | None, prior: PriorSummary | None
) -> str:
    lines = [
        "| # | Prompt (truncated) | Started (UTC) | Agent time spent "
        "| Human think time |",
        "|---|---|---|---|---|",
    ]

    totals = Totals()

    for i, turn in enumerate(turns):
        if turn.number == skip_duplicate:
            totals.excluded.append(turn.number)
            continue

        started = turn.started_at.strftime("%H:%M:%S")
        agent_seconds = turn.agent_seconds
        agent_cell = (
            _format_duration(agent_seconds) if agent_seconds is not None else "—"
        )
        agent_flag = ""
        if agent_seconds is not None and agent_seconds > AGENT_TIME_IMPLAUSIBLE_SECONDS:
            agent_flag = " ⚠️"
        else:
            totals.agent_seconds += agent_seconds or 0.0

        next_turn = turns[i + 1] if i + 1 < len(turns) else None
        if next_turn is not None and turn.agent_ended_at is not None:
            think_seconds = (next_turn.started_at - turn.agent_ended_at).total_seconds()
            think_cell = _format_duration(think_seconds)
            if think_seconds > THINK_TIME_OUTLIER_SECONDS:
                think_cell += " ⏳"
                totals.outlier_turns += 1
            else:
                totals.think_seconds += think_seconds
                totals.think_samples += 1
        else:
            think_cell = "—"

        totals.turns += 1
        totals.input_tokens += turn.input_tokens
        totals.output_tokens += turn.output_tokens
        totals.cache_creation_tokens += turn.cache_creation_tokens
        totals.cache_read_tokens += turn.cache_read_tokens

        lines.append(
            f"| {turn.number} | {turn.prompt} | {started} "
            f"| {agent_cell}{agent_flag} | {think_cell} |"
        )

    lines.append("")
    lines.append(f"**Total turns:** {totals.turns}")
    if totals.excluded:
        lines.append(
            f"**Excluded as duplicates:** {', '.join(map(str, totals.excluded))}"
        )
    lines.append(f"**Total agent time:** {_format_duration(totals.agent_seconds)}")
    lines.append(
        f"**Total human think time:** {_format_duration(totals.think_seconds)}"
    )
    if totals.think_samples:
        avg = totals.think_seconds / totals.think_samples
        lines.append(f"**Average think time:** {_format_duration(avg)}")
    lines.append(
        f"**Think-time outliers excluded (>{THINK_TIME_OUTLIER_SECONDS // 60}m):** "
        f"{totals.outlier_turns}"
    )
    lines.append(
        "**Tokens (input / output / cache write / cache read):** "
        f"{totals.input_tokens:,} / {totals.output_tokens:,} / "
        f"{totals.cache_creation_tokens:,} / {totals.cache_read_tokens:,}"
    )

    if prior is not None:
        lines.append("")
        lines.append("## Combined Summary")
        lines.append("")
        combined_turns = prior.total_turns + totals.turns
        combined_agent = prior.total_agent_seconds + totals.agent_seconds
        combined_think = prior.total_think_seconds + totals.think_seconds
        combined_outliers = prior.outlier_turns_excluded + totals.outlier_turns
        lines.append(
            f"**Through turn:** {turns[-1].number if turns else prior.through_turn}"
        )
        lines.append(f"**Total turns:** {combined_turns}")
        lines.append(f"**Total agent time:** {_format_duration(combined_agent)}")
        lines.append(f"**Total human think time:** {_format_duration(combined_think)}")
        lines.append(f"**Think-time outliers excluded:** {combined_outliers}")
        lines.append(
            "**Tokens (input / output / cache write / cache read):** "
            f"{prior.total_input_tokens + totals.input_tokens:,} / "
            f"{prior.total_output_tokens + totals.output_tokens:,} / "
            f"{prior.total_cache_creation_tokens + totals.cache_creation_tokens:,} / "
            f"{prior.total_cache_read_tokens + totals.cache_read_tokens:,}"
        )

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "session",
        help="Session id (looked up under ~/.claude/projects/*/) or a .jsonl path",
    )
    parser.add_argument(
        "--skip-duplicate",
        type=int,
        default=None,
        metavar="N",
        help="Turn number to exclude as a duplicate",
    )
    parser.add_argument(
        "--prior-summary",
        type=Path,
        default=None,
        metavar="PATH",
        help="Prior totals JSON to fold into a Combined Summary section",
    )
    args = parser.parse_args(argv)

    transcript = find_transcript(args.session)
    turns = load_turns(transcript)
    prior = PriorSummary.load(args.prior_summary) if args.prior_summary else None

    sys.stdout.write(render_report(turns, args.skip_duplicate, prior))


if __name__ == "__main__":
    main()
