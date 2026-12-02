"""The kit's Bash guard is switched on in this repo (bramblestack Engineering Foundation, AC-107).

The guard (`.claude/hooks/guard-bash.sh`) only runs when `.claude/settings.json`
sends Bash commands to it. A repo that already had its own settings file when the
kit was added keeps that file, so this test fails until the kit's hook entries are
merged into it by hand.
"""

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
GUARD = ".claude/hooks/guard-bash.sh"


def test_kit_the_bash_guard_runs_for_every_bash_command() -> None:
    assert (REPO / GUARD).is_file(), f"{GUARD} is missing"
    settings = json.loads((REPO / ".claude" / "settings.json").read_text())

    entries = settings.get("hooks", {}).get("PreToolUse", [])
    commands = [
        hook.get("command", "")
        for entry in entries
        if entry.get("matcher") == "Bash"
        for hook in entry.get("hooks", [])
    ]

    assert any(GUARD in command for command in commands), (
        "merge the kit's PreToolUse entry for Bash into .claude/settings.json"
    )
