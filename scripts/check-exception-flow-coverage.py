#!/usr/bin/env python3
"""Verify UC exception flow coverage.

Every UC with a main flow MUST have exception/alternative flows,
unless explicitly exempted via frontmatter. Catches E4 (broken process logic).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MAIN_FLOW_RE = re.compile(r"^##\s+Main\s+Flow", re.IGNORECASE | re.MULTILINE)
ALT_FLOW_RE = re.compile(r"^##\s+(Alternative|Alternate|Exception|Error)\s+Flows?", re.IGNORECASE | re.MULTILINE)
YAML_EXEMPT_RE = re.compile(r"exception_flows\s*:\s*none", re.IGNORECASE)


def read_frontmatter(text: str) -> dict[str, str]:
    """Naive YAML frontmatter parser for simple key: value pairs."""
    if not text.startswith("---"):
        return {}
    end = text.find("---", 3)
    if end == -1:
        return {}
    fm: dict[str, str] = {}
    for line in text[3:end].splitlines():
        line = line.strip()
        if ":" in line:
            key, _, val = line.partition(":")
            fm[key.strip()] = val.strip()
    return fm


def check_uc_file(path: Path) -> dict | None:
    text = path.read_text(encoding="utf-8")
    has_main = bool(MAIN_FLOW_RE.search(text))
    has_alt = bool(ALT_FLOW_RE.search(text))
    fm = read_frontmatter(text)

    if not has_main:
        return None  # no main flow → not an actionable UC, skip

    if has_alt:
        return None  # covered

    if fm.get("exception_flows") == "none":
        return None  # explicitly exempted

    return {
        "file": str(path),
        "violation": "missing_exception_flows",
        "severity": "BLOCK",
        "detail": "UC has Main Flow but no Alternative/Exception Flows section",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify UC exception flow coverage")
    parser.add_argument("--module-root", type=Path, required=True)
    parser.add_argument("--mode", choices=("lite", "hybrid", "formal"), default="hybrid")
    parser.add_argument("--json", action="store_true", default=True)
    args = parser.parse_args()

    uc_dir = args.module_root / "usecases"
    violations: list[dict] = []
    uc_files: list[Path] = []

    if uc_dir.is_dir():
        uc_files = sorted(uc_dir.glob("uc-*.md"))
    else:
        # also check for usecases alongside module root (flat structure)
        uc_files = sorted(args.module_root.glob("usecases/uc-*.md"))

    for uc_file in uc_files:
        v = check_uc_file(uc_file)
        if v:
            violations.append(v)

    # Mode-gated severity: in lite mode, downgrade BLOCK to WARN
    for v in violations:
        if v["severity"] == "BLOCK" and args.mode == "lite":
            v["severity"] = "WARN"

    has_block = any(v["severity"] == "BLOCK" for v in violations)
    pass_verdict = not has_block
    result = {"pass": pass_verdict, "uc_files_checked": len(uc_files), "violations": violations}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if pass_verdict else 1)


if __name__ == "__main__":
    main()
